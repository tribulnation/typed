"""WebSocket transport: every stream over one connection."""

from typing_extensions import Any, Literal, TypedDict
from dataclasses import dataclass, field
import asyncio

import orjson
from websockets.exceptions import WebSocketException

from typed_core.exceptions import AuthError, NetworkError
from typed_core.ws import StreamsRpc
from typed_core.ws.streams_rpc import Message

from ..auth import WINDOW, Credentials, command
from ..errors import ws_error


class Request(TypedDict):
  """One subscription change, before it gets its `id`."""

  method: Literal['SUBSCRIBE', 'UNSUBSCRIBE']
  stream: str
  private: bool


@dataclass
class BackpackSocket(StreamsRpc[Request, Any, Any, bool, Any, Any]):
  """Backpack's streams connection.

  Connects on first use. A dropped connection ends its streams with `NetworkError`, and the
  next subscription opens another one. Backpack pings it, which `websockets` answers.
  """

  credentials: Credentials | None = field(kw_only=True)
  """`None` allows only public streams."""

  def parse_msg(self, msg: str | bytes, /) -> Message[Any, Any]:
    """Route one message to the stream or the request it belongs to. One that cannot be read
    ends the connection, since it may be the reply or the push that somebody waits for."""
    try:
      frame = orjson.loads(msg)
      if frame.get('id', '') is None:
        # An error of the connection, not of one request.
        raise ws_error(frame['error'])
      elif 'stream' in frame:
        return {
          'kind': 'subscription',
          'channel': frame['stream'],
          'notification': frame['data'],
        }
      else:
        return {'kind': 'response', 'id': int(frame['id']), 'response': frame}
    except (AttributeError, LookupError, TypeError, ValueError) as e:
      raise NetworkError('Backpack sent a message that cannot be read') from e

  def signature(self, method: Literal['SUBSCRIBE', 'UNSUBSCRIBE']) -> list[str]:
    """The `signature` of a private stream's request. Unsubscribing takes only the key.

    Raises:
      AuthError: The client has no credentials.
    """
    if self.credentials is None:
      raise AuthError('This stream needs credentials, but the client has none.')
    if method == 'UNSUBSCRIBE':
      return [self.credentials.api_key]
    else:
      signed = self.credentials.sign([command('subscribe')])
      return [self.credentials.api_key, signed.value, signed.timestamp, WINDOW]

  async def rpc_send(self, id: int, req: Request, /):
    """Send a request under `id`, signed if its stream is private."""
    frame: dict[str, Any] = {
      'id': str(id),
      'method': req['method'],
      'params': [req['stream']],
    }
    if req['private']:
      frame['signature'] = self.signature(req['method'])
    ws = await self.ws
    try:
      await ws.send(orjson.dumps(frame).decode())
    except WebSocketException as e:
      raise NetworkError('Error sending message') from e

  async def change_subscription(
    self, method: Literal['SUBSCRIBE', 'UNSUBSCRIBE'], stream: str, private: bool | None
  ) -> Any:
    """Subscribe or unsubscribe and return the acknowledgement, waiting at most `timeout`.

    Raises:
      ApiError: Backpack rejected it.
      NetworkError: The connection dropped or no reply arrived in time.
    """
    request: Request = {'method': method, 'stream': stream, 'private': bool(private)}
    try:
      reply = await asyncio.wait_for(
        self.rpc_request(request), self.timeout.total_seconds()
      )
    except asyncio.TimeoutError as e:
      raise NetworkError(f'No reply to {method} in {self.timeout}') from e
    if reply['error'] is not None:
      raise ws_error(reply['error'])
    return reply

  async def request_subscription(self, channel: str, params: bool | None = None) -> Any:
    """Subscribe to one stream, signed if `params` says that it is private."""
    return await self.change_subscription('SUBSCRIBE', channel, params)

  async def request_unsubscription(
    self, channel: str, params: bool | None = None
  ) -> Any:
    """Unsubscribe from one stream, signed if `params` says that it is private."""
    return await self.change_subscription('UNSUBSCRIBE', channel, params)
