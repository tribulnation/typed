"""The HTTP clients: the legacy API's, and the trading API's, which signs every request."""

from typing_extensions import Any, ClassVar, Mapping, Self, TypeVar
from dataclasses import dataclass, field
import json

import httpx

from typed_core.http import HttpClient
from typed_core.validation import validator

from ..auth import Credentials
from ..endpoint.rpc import Method, RpcClient
from ..exc import AuthError
from ..response import read_response
from ..types import timestamp_millis

T = TypeVar('T')


@dataclass(kw_only=True)
class HttpRpcClient(RpcClient):
  """HTTP client of one host."""

  base_url: str
  """Base URL, without a trailing slash."""
  http: HttpClient = field(default_factory=HttpClient)
  """Connection pool."""
  validate: bool = True
  """Validate responses by default."""

  async def __aenter__(self) -> Self:
    """Take ownership of the connection pool; it connects on first use."""
    await self.http.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    """Close the connection pool."""
    await self.http.__aexit__(exc_type, exc_value, traceback)

  def headers(self, *, method: Method, target: str, body: bytes) -> dict[str, str]:
    """The headers of one request; see `Credentials.headers` for the arguments."""
    return {'content-type': 'application/json'} if body else {}

  async def request(
    self,
    method: Method,
    path: str,
    values: Mapping[str, Any],
    *,
    validator: validator[T],
    validate: bool | None = None,
  ) -> T:
    """Send one request (see `RpcClient.request`)."""
    if method == 'POST':
      url, body = httpx.URL(self.base_url + path), json.dumps(values).encode()
    else:
      url, body = httpx.URL(self.base_url + path, params=values or None), b''
    response = await self.http.request(
      method,
      str(url),
      content=body or None,
      headers=self.headers(method=method, target=url.raw_path.decode(), body=body),
    )
    result = read_response(response)
    if self.validate if validate is None else validate:
      return validator.python(result)
    else:
      return result


@dataclass(kw_only=True)
class SignedHttpRpcClient(HttpRpcClient):
  """HTTP client of the trading API, where every call is signed, reads included."""

  credentials: Credentials | None
  """The API key; `None` on a public client."""
  signed_at: ClassVar[int] = 0
  """Signing time of the last request of any client, in epoch milliseconds."""

  def headers(self, *, method: Method, target: str, body: bytes) -> dict[str, str]:
    """The headers of one signed request.

    Raises:
      AuthError: The client is public.
    """
    if self.credentials is None:
      raise AuthError('This call needs an API key: build the client with `private_key`')
    # Two equal requests signed in the same millisecond would be one to Variational.
    # Variational takes times up to a second ahead; further, the computer's clock went back.
    now, last = timestamp_millis.now(), SignedHttpRpcClient.signed_at
    signed_at = last + 1 if now <= last < now + 1000 else now
    SignedHttpRpcClient.signed_at = signed_at
    signed = self.credentials.headers(
      method=method, target=target, body=body, timestamp=signed_at
    )
    return {**super().headers(method=method, target=target, body=body), **signed}
