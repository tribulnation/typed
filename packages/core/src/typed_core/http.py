from typing_extensions import Any, Mapping
from dataclasses import dataclass, field
import asyncio
import os
import httpx

from typed_core.exceptions import NetworkError


@dataclass
class HttpClient:
  """Managed HTTP client, wrapping `httpx.AsyncClient`.

  ### Concurrency Contract
  1. Connection: single owner via `async with`, also supports lazy no-owner use
  2. Requests: many concurrent callers OK
  """

  limits: httpx.Limits | None = None
  """Explicit connection pool limits, used as given: they override `keepalive_expiry` and
  the environment-proxy rule."""
  timeout: float | httpx.Timeout | None = field(default=5.0, kw_only=True)
  """Default request timeout; `None` disables timeouts."""
  proxy: str | httpx.Proxy | None = field(default=None, kw_only=True, repr=False)
  """Explicit proxy for HTTP and HTTPS, overriding environment proxy routing."""
  trust_env: bool = field(default=True, kw_only=True)
  """Read HTTPX environment settings, including proxies and certificate locations."""
  keepalive_expiry: float = field(default=50.0, kw_only=True)
  """Seconds an idle connection stays pooled for reuse (HTTPX's own default is 5).

  A new connection costs a TCP and a TLS handshake, two extra round trips before the
  request. The default stays below the 60-second idle timeout common on load balancers, so
  the client normally closes an idle connection before the server does. Ignored when
  `limits` is given, and behind an environment proxy (uppercase `HTTP_PROXY` or
  `HTTPS_PROXY`), where no idle connection is kept.
  """
  lock: asyncio.Lock = field(default_factory=asyncio.Lock, init=False, repr=False)
  _client: httpx.AsyncClient | None = None

  def pool_limits(self) -> httpx.Limits:
    """The connection pool limits in effect: explicit `limits`, else none kept behind an
    environment proxy, else idle connections kept `keepalive_expiry` seconds."""
    if self.limits is not None:
      return self.limits
    elif os.environ.get('HTTPS_PROXY') or os.environ.get('HTTP_PROXY'):
      return httpx.Limits(max_keepalive_connections=0)
    else:
      return httpx.Limits(keepalive_expiry=self.keepalive_expiry)

  @property
  async def client(self) -> httpx.AsyncClient:
    async with self.lock:
      if self._client is None:
        self._client = await httpx.AsyncClient(
          limits=self.pool_limits(),
          timeout=self.timeout,
          proxy=self.proxy,
          trust_env=self.trust_env,
        ).__aenter__()
      return self._client

  async def __aenter__(self):
    """Take ownership without connecting; the underlying client opens lazily on first use."""
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    """Close the underlying client if one was opened.

    Shielded, so an exit cancelled while waiting for the lock (a request is opening the
    client) still closes it once the lock is free, instead of leaving it open.
    """
    async def close():
      """Close and forget the underlying client, under the lock."""
      async with self.lock:
        if self._client is not None:
          client, self._client = self._client, None
          await client.__aexit__(exc_type, exc_value, traceback)

    await asyncio.shield(close())

  async def request(
    self,
    method: str,
    url: str,
    *,
    content: httpx._types.RequestContent | None = None,
    data: httpx._types.RequestData | None = None,
    files: httpx._types.RequestFiles | None = None,
    json: Any | None = None,
    params: Mapping[str, Any] | None = None,
    headers: httpx._types.HeaderTypes | None = None,
    cookies: httpx._types.CookieTypes | None = None,
    auth: httpx._types.AuthTypes
    | httpx._client.UseClientDefault
    | None = httpx.USE_CLIENT_DEFAULT,
    follow_redirects: bool | httpx._client.UseClientDefault = httpx.USE_CLIENT_DEFAULT,
    timeout: httpx._types.TimeoutTypes
    | httpx._client.UseClientDefault = httpx.USE_CLIENT_DEFAULT,
    extensions: httpx._types.RequestExtensions | None = None,
  ):
    try:
      client = await self.client
      return await client.request(
        method,
        url,
        params=params,
        cookies=cookies,
        json=json,
        content=content,
        data=data,
        files=files,
        auth=auth,
        follow_redirects=follow_redirects,
        timeout=timeout,
        extensions=extensions,
        headers=headers,
      )
    except httpx.HTTPError as e:
      target = httpx.URL(url).copy_with(userinfo=b'', query=None, fragment=None)
      # Transport messages can repeat the signed URL; don't copy their arguments
      # or include their traceback in ordinary exception logging.
      raise NetworkError(
        f'Error sending request to {method} {target} ({type(e).__name__})',
        sent=request_sent(e),
      ) from without_message(e)


NOT_SENT: tuple[type[httpx.HTTPError], ...] = (
  httpx.ConnectError,
  httpx.ConnectTimeout,
  httpx.PoolTimeout,
  httpx.ProxyError,
  httpx.UnsupportedProtocol,
)
"""Failures before any byte of the request left: no connection, or none free in time."""
SENT: tuple[type[httpx.HTTPError], ...] = (
  httpx.ReadTimeout,
  httpx.ReadError,
  httpx.DecodingError,
  httpx.TooManyRedirects,
)
"""Failures after the whole request was written: reading or decoding the reply."""


def request_sent(error: httpx.HTTPError) -> bool | None:
  """Whether the request that failed with `error` reached the server.

  `False` for a connection failure, `True` for a failure reading the reply, `None` when it
  cannot be told: a write failure or timeout (part of the request may have left), a
  server that closed the connection without replying (`RemoteProtocolError`), or any
  other transport error.

  Args:
    error: The error HTTPX raised.
  """
  if isinstance(error, NOT_SENT):
    return False
  if isinstance(error, SENT):
    return True
  return None


def without_message(error: httpx.HTTPError) -> httpx.HTTPError | None:
  """A new error of the same type as `error`, named only by its type.

  Kept as the `NetworkError`'s cause, so callers can still inspect the transport error's
  type, while its message, which can repeat a signed URL, and its traceback are dropped.
  `None` if the type cannot be rebuilt from a message alone.

  Args:
    error: The error HTTPX raised.
  """
  try:
    return type(error)(type(error).__name__)
  except Exception:
    return None
