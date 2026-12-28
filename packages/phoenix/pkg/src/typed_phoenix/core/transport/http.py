"""The REST transport, of the API and of the historical files."""

from typing_extensions import Any, Mapping, TypeVar
from dataclasses import dataclass

import httpx

from typed_core.http import HttpClient
from typed_core.validation import validator

from ..auth import TOKEN_ERRORS, Session
from ..endpoint.rpc import Meta, Method, RpcClient
from ..envelope import error_code, raise_http_error, unwrap

T = TypeVar('T')


def refuses_token(response: httpx.Response) -> bool:
  """Whether a reply says that the token is not valid."""
  if response.status_code not in (401, 409):
    return False
  try:
    return error_code(response.json()) in TOKEN_ERRORS
  except ValueError:
    return False


@dataclass(kw_only=True)
class RestClient(RpcClient):
  """The REST calls to one host."""

  base_url: str
  http: HttpClient
  session: Session | None = None
  """The login, on the host that has one. Once open, every call carries its token."""
  validate: bool = True
  """Validate responses by default."""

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
    """Send one request (see `RpcClient.request`)."""
    response = await self.send(method, path, values, login='auth' in meta)
    result: Any
    if not meta.get('file'):
      result = unwrap(response)
    elif response.is_success:
      result = response.content
    else:
      raise_http_error(response)
    if meta.get('auth') == 'logout' and self.session is not None:
      self.session.token = None
    if self.validate if validate is None else validate:
      return validator.python(result)
    else:
      return result

  async def send(
    self, method: Method, path: str, values: Mapping[str, Any], *, login: bool
  ) -> httpx.Response:
    """Send one request, and again with a new login if its token is refused: nothing ran."""

    async def attempt(headers: Mapping[str, str]) -> httpx.Response:
      """Send it once."""
      return await self.http.request(
        method,
        self.base_url + path,
        params=values if method == 'GET' else None,
        json=values if method == 'POST' else None,
        headers=headers,
      )

    session = self.session
    if session is None:
      return await attempt({})
    headers = await session.login() if login else session.headers()
    response = await attempt(headers)
    if headers and refuses_token(response):
      session.forget(headers)
      response = await attempt(await session.login())
    return response
