"""HTTP transport: signing, sending and unwrapping."""

from typing_extensions import Any, Mapping
from dataclasses import dataclass, field

import httpx
import orjson

from typed_core.exceptions import AuthError
from typed_core.http import HttpClient

from ..auth import WINDOW, Credentials, command
from ..endpoint.rpc import Method
from ..errors import unwrap_http


def signed_fields(body: Mapping[str, Any]) -> list[tuple[str, str]]:
  """The names and values of a body that Backpack signs: all but the nested objects."""
  flat = {name: value for name, value in body.items() if not isinstance(value, dict)}
  return httpx.QueryParams(flat).multi_items()


@dataclass(kw_only=True)
class HttpTransport:
  """Sends requests to one region's HTTP host."""

  base_url: str
  credentials: Credentials | None
  """`None` allows only public requests."""
  http: HttpClient = field(default_factory=HttpClient)

  async def request(
    self, method: Method, path: str, params: Any, *, instruction: str | None
  ) -> Any:
    """Send one request and return the body of its response.

    Args:
      method: HTTP method.
      path: Request path.
      params: JSON values, sent as the query string of a `GET` and as the body otherwise.
      instruction: Name of the operation to sign, or `None` for a public request.

    Raises:
      AuthError: The request needs credentials and the client has none.
      ApiError: Backpack answered with an error.
    """
    headers: dict[str, str] = {}
    query = body = None
    if method == 'GET':
      query = httpx.QueryParams(params)
      fields = [query.multi_items()]
    else:
      fields = [
        signed_fields(x) for x in (params if isinstance(params, list) else [params])
      ]
      body = orjson.dumps(params)
      headers['Content-Type'] = 'application/json'
    if instruction is not None:
      if self.credentials is None:
        raise AuthError(f'{path} needs credentials, but the client has none.')
      signature = self.credentials.sign(command(instruction, x) for x in fields)
      headers |= {
        'X-API-Key': self.credentials.api_key,
        'X-Signature': signature.value,
        'X-Timestamp': signature.timestamp,
        'X-Window': WINDOW,
      }
    return unwrap_http(
      await self.http.request(
        method, self.base_url + path, params=query, content=body, headers=headers
      )
    )
