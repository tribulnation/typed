"""HTTP transport: signing, sending and unwrapping."""

from typing_extensions import Any, Mapping
from dataclasses import dataclass, field
from urllib.parse import unquote_plus, urlencode

import httpx
import orjson

from typed_core.exceptions import AuthError
from typed_core.http import HttpClient

from ..auth import Credentials, auth_headers, timestamp
from ..endpoint.rpc import Method
from ..envelope import unwrap_http


SIZE_HEADER = {'X-Gate-Size-Decimal': '1'}
"""Without it, Gate cuts the decimals off futures sizes."""


def query_value(value: object) -> str:
  """Format a JSON value for the query string."""
  if isinstance(value, bool):
    return str(value).lower()
  elif isinstance(value, list):
    return ','.join(map(query_value, value))
  else:
    return str(value)


@dataclass(kw_only=True)
class HttpTransport:
  """Sends requests to Gate's HTTP host."""

  base_url: str
  credentials: Credentials | None
  """`None` allows only public requests."""
  http: HttpClient = field(default_factory=HttpClient)

  async def request(
    self,
    method: Method,
    path: str,
    *,
    query: Mapping[str, Any],
    body: Any,
    headers: Mapping[str, str],
    public: bool,
    envelope: bool,
  ) -> Any:
    """Send one request and return its result.

    Args:
      method: HTTP method.
      path: Request path after `/api/v4`.
      query: JSON values of the query string.
      body: JSON body, or `None` to send none.
      headers: Headers of this request, which Gate does not sign.
      public: Send it without credentials.
      envelope: Whether the reply wraps its result in an object with `data`.

    Raises:
      AuthError: The request needs credentials and the client has none.
    """
    encoded = urlencode({key: query_value(value) for key, value in query.items()})
    url = httpx.URL(self.base_url + path).copy_with(query=encoded.encode() or None)
    content = b'' if body is None else orjson.dumps(body)
    headers = {**headers, **SIZE_HEADER}
    if content:
      headers['Content-Type'] = 'application/json'
    if not public:
      if self.credentials is None:
        raise AuthError(f'{path} needs credentials, but the client has none.')
      headers |= auth_headers(
        self.credentials,
        timestamp=timestamp(),
        method=method,
        path=url.path,
        # Gate signs the query as it reads it, not as it is sent.
        query=unquote_plus(encoded),
        body=content,
      )
    response = await self.http.request(
      method, str(url), content=content or None, headers=headers
    )
    return unwrap_http(response, envelope=envelope)
