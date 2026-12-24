"""Transport of the Hyperliquid-compatible API: `POST /info` and `POST /exchange`, or the
same two over the WebSocket, which also carries the subscriptions."""

from typing_extensions import Any, Literal, Mapping, TypeVar
from dataclasses import dataclass, field

from typed_core.http import HttpClient
from typed_core.util import StreamManager
from typed_core.validation import validator

from .. import envelope
from ..endpoint.hyperliquid import HyperliquidClient, Transport
from ..exc import AuthError, BadRequest, NetworkError
from ..hyperliquid_auth import ActionSigner
from .http import should_validate
from .ws.hyperliquid import HyperliquidSocket, subscription_key

T = TypeVar('T')

SUBSCRIPTION_TYPES = {'user': 'userEvents'}
"""The subscription type of a channel whose messages arrive under another name."""


@dataclass(kw_only=True)
class HyperliquidTransport(HyperliquidClient):
  """`HyperliquidClient` over HTTP and one WebSocket connection, for one chain."""

  base_url: str
  """API root, e.g. `https://api.gains.trade/hl/arbitrum`."""
  http: HttpClient = field(default_factory=HttpClient)
  socket: HyperliquidSocket
  signer: ActionSigner | None = None
  """Signs exchange actions; `None` without an agent key."""
  validate: bool = True

  async def __aenter__(self):
    await self.http.__aenter__()
    await self.socket.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    try:
      await self.http.__aexit__(exc_type, exc_value, traceback)
    finally:
      await self.socket.__aexit__(exc_type, exc_value, traceback)

  async def post(
    self, path: Literal['info', 'exchange'], payload: Mapping[str, Any]
  ) -> Any:
    """`POST` one payload and return the decoded reply, raising on a failed status.

    Raises:
      NetworkError: The connection failed, or an action got a 5xx: it may have been executed.
    """
    response = await self.http.request('POST', f'{self.base_url}/{path}', json=payload)
    if path == 'exchange' and response.is_server_error:
      raise NetworkError(f'The API answered {response.status_code}', response.text)
    return envelope.trading_result(response)

  async def info(
    self,
    query: Mapping[str, Any],
    *,
    transport: Transport,
    validator: validator[T] | None = None,
    validate: bool | None = None,
  ) -> T:
    """Send one info query; see `HyperliquidClient.info`.

    Raises:
      BadRequest: The market does not exist: the venue answers `null`.
    """
    if transport == 'http':
      reply = await self.post('info', query)
    else:
      reply = await self.socket.post({'type': 'info', 'payload': query})
    if reply is None and ('coin' in query or 'req' in query):
      raise BadRequest('Unknown market', query)
    return self.result(reply, validator=validator, validate=validate)

  async def exchange(
    self,
    action: Mapping[str, Any],
    *,
    expires_after: int | None,
    transport: Transport,
    validator: validator[T] | None = None,
    validate: bool | None = None,
  ) -> T:
    """Sign and send one exchange action; see `HyperliquidClient.exchange`.

    Raises:
      AuthError: The client has no agent key.
    """
    if self.signer is None:
      raise AuthError('This call needs an agent key: build the client with `agent`.')
    signed = self.signer.sign(action, expires_after=expires_after)
    if transport == 'http':
      reply = await self.post('exchange', signed)
    else:
      reply = await self.socket.post({'type': 'action', 'payload': signed})
    return self.result(reply, validator=validator, validate=validate)

  def result(
    self, reply: Any, *, validator: validator[T] | None, validate: bool | None
  ) -> T:
    """Raise the error a reply carries, else validate it."""
    payload = envelope.hyperliquid_result(reply)
    if validator is not None and should_validate(self.validate, validate):
      return validator.python(payload)
    else:
      return payload

  def subscribe(
    self,
    channel: str,
    parameters: Mapping[str, Any],
    *,
    validator: validator[T] | None = None,
    validate: bool | None = None,
  ) -> StreamManager[T, Any, Any]:
    """Subscribe to one channel; see `HyperliquidClient.subscribe`."""
    manager = self.socket.subscribe(
      subscription_key(channel, parameters),
      parameters,
      request_channel=SUBSCRIPTION_TYPES.get(channel, channel),
    )
    if validator is not None and should_validate(self.validate, validate):
      return manager.map(validator.python)
    else:
      return manager
