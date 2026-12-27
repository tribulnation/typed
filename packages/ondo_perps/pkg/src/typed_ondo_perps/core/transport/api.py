"""The REST client: signing, the envelope, errors and validation."""

from typing_extensions import Any, Mapping, Self, TypeVar
from dataclasses import dataclass, field
import json

import httpx

from typed_core.http import HttpClient
from typed_core.validation import validator

from ..auth import Credentials
from ..endpoint.rpc import Meta, Method, RpcClient
from ..envelope import unwrap

T = TypeVar('T')


def query(values: Mapping[str, Any]) -> dict[str, Any]:
  """`values` as query parameters: Ondo Perps takes a list as comma-separated text."""
  return {
    key: ','.join(value) if isinstance(value, list) else value
    for key, value in values.items()
  }


@dataclass(kw_only=True)
class ApiClient(RpcClient):
  """REST client of one environment."""

  base_url: str
  """REST base URL."""
  credentials: Credentials
  """The API key and login token, as far as the client has them."""
  http: HttpClient = field(default_factory=HttpClient)
  """REST connection pool."""
  validate: bool = True
  """Validate responses by default."""

  async def __aenter__(self) -> Self:
    """Take ownership of the REST connection pool; it connects on first use."""
    await self.http.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    """Close the REST connection pool."""
    await self.http.__aexit__(exc_type, exc_value, traceback)

  def auth_headers(
    self, meta: Meta, method: Method, target: bytes, body: bytes
  ) -> Mapping[str, str]:
    """The headers that authenticate one request, as its `meta` asks.

    Raises:
      AuthError: The client lacks the credentials the call needs.
    """
    auth = meta.get('auth')
    if auth == 'token':
      return {'Authorization': f'Bearer {self.credentials.require_token()}'}
    elif auth == 'optional' and self.credentials.api_key is None:
      return {}
    else:
      return self.credentials.require_api_key().headers(method, target, body)

  async def request(
    self,
    method: Method,
    path: str,
    values: Mapping[str, Any],
    *,
    meta: Meta,
    validator: validator[T],
    validate: bool | None = None,
  ) -> T:
    """Send one REST request (see `RpcClient.request`)."""
    url = httpx.URL(self.base_url + path)
    body = b''
    if method in ('POST', 'PUT', 'PATCH') or meta.get('body'):
      body = json.dumps(values, separators=(',', ':')).encode()
    elif values:
      url = url.copy_with(params=query(values))
    # Signed over the path, query and body exactly as they are sent.
    headers = self.auth_headers(meta, method, url.raw_path, body)
    response = await self.http.request(
      method,
      str(url),
      content=body or None,
      headers={**headers, 'Content-Type': 'application/json'} if body else headers,
    )
    result = unwrap(response, envelope=meta.get('envelope'))
    should_validate = self.validate if validate is None else validate
    if should_validate:
      return validator.python(result)
    else:
      return result
