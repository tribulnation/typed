"""The API client: signing, the envelope, errors and validation, over REST and the
WebSocket's trading operations.
"""

from typing_extensions import Any, Mapping, Self, TypeVar
from dataclasses import dataclass, field

from typed_core.http import HttpClient
from typed_core.validation import validator

from ..auth import Credentials
from ..endpoint.rpc import Meta, Method, RpcClient
from ..envelope import unwrap
from .ws import SocketConnection

T = TypeVar('T')


@dataclass(kw_only=True)
class ApiClient(RpcClient):
  """Request/reply client of one deployment."""

  base_url: str
  """REST base URL."""
  socket: SocketConnection
  """The WebSocket connection, shared with the streams, which owns it."""
  http: HttpClient = field(default_factory=HttpClient)
  """REST connection pool."""
  credentials: Credentials
  """The account and its signing key, as far as the client has them."""
  headers: Mapping[str, str] = field(default_factory=dict, repr=False)
  """Sent with every REST request: the rate limit API key, if any."""
  validate: bool = True
  """Validate responses by default."""

  async def __aenter__(self) -> Self:
    """Take ownership of the REST connection pool; it connects on first use."""
    await self.http.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    """Close the REST connection pool."""
    await self.http.__aexit__(exc_type, exc_value, traceback)

  def checked(self, result: Any, validator: validator[T], validate: bool | None) -> T:
    """`result`, validated unless validation is off."""
    should_validate = self.validate if validate is None else validate
    if should_validate:
      return validator.python(result)
    else:
      return result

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
    if meta.get('default_account'):
      values = self.credentials.with_account(values)
    if (operation := meta.get('sign')) is not None:
      values = self.credentials.sign(
        operation, values, unsigned=meta.get('unsigned', [])
      )
    response = await self.http.request(
      method,
      self.base_url + path,
      params=values if method == 'GET' else None,
      json=values if method == 'POST' else None,
      headers=self.headers,
    )
    result = unwrap(response, frame=meta.get('envelope') == 'frame')
    return self.checked(result, validator, validate)

  async def send(
    self,
    operation: str,
    values: Mapping[str, Any],
    *,
    validator: validator[T],
    validate: bool | None = None,
  ) -> T:
    """Send one operation over the WebSocket (see `RpcClient.send`)."""
    body = self.credentials.sign(operation, values)
    result = await self.socket.operate(operation, body)
    return self.checked(result, validator, validate)
