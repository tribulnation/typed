"""HTTP transport: signing, sending and unwrapping."""

from typing_extensions import Any, Literal, Mapping
from dataclasses import dataclass, field
from urllib.parse import urlencode

import httpx
import orjson

from typed_core.exceptions import AuthError
from typed_core.http import HttpClient

from ..auth import Credentials, auth_headers, http_timestamp
from ..envelope import unwrap_http


def query_value(value: object) -> str:
  """Format a JSON value for the query string."""
  return str(value).lower() if isinstance(value, bool) else str(value)


@dataclass(kw_only=True)
class HttpTransport:
  """Sends requests to one site's HTTP host."""

  base_url: str
  demo: bool
  """Whether to send the header that selects demo trading."""
  credentials: Credentials | None
  """`None` allows only public requests."""
  http: HttpClient = field(default_factory=HttpClient)

  async def request(
    self,
    method: Literal['GET', 'POST'],
    path: str,
    params: Any,
    *,
    headers: Mapping[str, str],
    public: bool,
  ) -> Any:
    """Send one request and return the `data` of its response.

    Args:
      method: HTTP method.
      path: Request path.
      params: JSON values, sent as the query string of a `GET` or the body of a `POST`.
      headers: Headers of this request, which OKX does not sign.
      public: Send it without credentials.

    Raises:
      AuthError: The request needs credentials and the client has none.
    """
    url = httpx.URL(self.base_url + path)
    headers = dict(headers)
    body = b''
    if method == 'POST':
      # Also without parameters, since OKX rejects an empty body.
      body = orjson.dumps(params)
      headers['Content-Type'] = 'application/json'
    elif params:
      query = {key: query_value(value) for key, value in params.items()}
      # Commas stay as they are, as in OKX's own examples.
      url = url.copy_with(query=urlencode(query, safe=',').encode())
    if self.demo:
      headers['x-simulated-trading'] = '1'
    if not public:
      if self.credentials is None:
        raise AuthError(f'{path} needs credentials, but the client has none.')
      headers |= auth_headers(
        self.credentials,
        timestamp=http_timestamp(),
        method=method,
        target=url.raw_path.decode(),
        body=body.decode(),
      )
    response = await self.http.request(
      method, str(url), content=body or None, headers=headers
    )
    return unwrap_http(response)
