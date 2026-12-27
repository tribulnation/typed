"""HTTP transport: signing, sending and unwrapping."""

from typing_extensions import Any, Literal, Self, TypeVar, cast
from dataclasses import dataclass, field
from types import UnionType
from urllib.parse import urlencode
import json

import httpx

from typed_core.http import HttpClient
from typed_core.validation import validator

from ..auth import Credentials, auth_headers
from ..endpoint.rpc import RpcClient, RpcMeta
from ..endpoint.wire import dump, fill
from ..envelope import unwrap
from ..exc import AuthError

T = TypeVar('T')


@dataclass(kw_only=True)
class HttpRpcClient(RpcClient):
  """Sends requests to one of Bitstamp's hosts. Connects on first use."""

  base_url: str
  credentials: Credentials | None = None
  """`None` allows only public requests."""
  validate: bool = True
  """Whether to validate responses, unless a call says otherwise."""
  http: HttpClient = field(default_factory=HttpClient)

  async def __aenter__(self) -> Self:
    """Open the connection pool."""
    await self.http.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    """Close the connection pool."""
    await self.http.__aexit__(exc_type, exc_value, traceback)

  async def request(
    self,
    request: object | None = None,
    *,
    method: Literal['GET', 'POST'],
    path: str,
    meta: RpcMeta,
    request_type: type | UnionType | None = None,
    response_type: type[T] | UnionType | None,
    validate: bool | None = None,
  ) -> T:
    """Send one request and return its response. See `RpcEndpoint.request`.

    Raises:
      AuthError: The request needs credentials and the client has none.
    """
    params = dump(request, request_type)
    url = httpx.URL(self.base_url + fill(path, params))
    body = content_type = ''
    if params and method == 'GET':
      url = url.copy_with(query=urlencode(params).encode())
    elif meta.get('json'):
      body, content_type = json.dumps(params), 'application/json'
    elif params:
      fields = {
        name: json.dumps(value) if isinstance(value, dict | list) else value
        for name, value in params.items()
      }
      body, content_type = urlencode(fields), 'application/x-www-form-urlencoded'
    headers: dict[str, str] = {}
    if body:
      headers['Content-Type'] = content_type
    if not meta.get('public'):
      if self.credentials is None:
        raise AuthError(f'{path} needs credentials, but the client has none.')
      headers |= auth_headers(
        self.credentials,
        method=method,
        host=url.host,
        target=url.raw_path.decode(),
        content_type=content_type,
        body=body,
      )
    response = await self.http.request(
      method, str(url), content=body or None, headers=headers
    )
    payload: Any = unwrap(response)
    if response_type is not None and (self.validate if validate is None else validate):
      return validator(cast(type[T], response_type)).python(payload)
    else:
      return payload
