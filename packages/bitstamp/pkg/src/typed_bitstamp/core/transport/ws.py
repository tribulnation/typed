"""WebSocket transport: every channel over one connection."""

from typing_extensions import Any, Literal, Self, TypedDict, TypeVar, cast
from dataclasses import dataclass
from decimal import Decimal
from types import UnionType
import json
import logging

from typed_core.util import Stream, StreamManager
from typed_core.validation import validator
from typed_core.ws import SerialReplies, Streams
from typed_core.ws.streams import Subscription

from ..endpoint.rpc import RpcClient
from ..endpoint.stream import StreamClient, StreamMeta
from ..exc import (
  ApiError,
  AuthError,
  BadRequest,
  LogicError,
  NetworkError,
  ValidationError,
)

T = TypeVar('T')

logger = logging.getLogger(__name__)

UNAUTHORIZED = 4009
"""Error code of a private channel without a valid token."""


CONFIRMATIONS = {
  'bts:subscribe': 'bts:subscription_succeeded',
  'bts:unsubscribe': 'bts:unsubscription_succeeded',
}
"""The event that confirms each request."""


class WebsocketToken(TypedDict):
  """What a private subscription needs."""

  token: str
  user_id: int


class Done(TypedDict):
  """Reply to a request that succeeded."""

  event: Literal['bts:subscription_succeeded', 'bts:unsubscription_succeeded']
  channel: str


class RejectionData(TypedDict):
  """Why a request was rejected."""

  code: int | None
  message: str


class Rejected(TypedDict):
  """Reply to a request that failed. It does not name the channel."""

  event: Literal['bts:error']
  data: RejectionData


@dataclass
class BitstampSocket(SerialReplies[Done | Rejected], Streams[Any, str, Done, Done]):
  """Bitstamp's WebSocket. Connects on first use.

  Replies have no identifier and errors do not name the channel, but they arrive in the
  order of the requests. A dropped connection ends every stream with `NetworkError`, and
  the next subscription opens another one.
  """

  async def send(self, msg: object):
    """Write one JSON frame."""
    ws = await self.ws
    await ws.send(json.dumps(msg))

  def parse_msg(self, msg: str | bytes) -> Subscription[Any] | None:
    """Route a push to its subscription, and a reply to the request waiting for it.

    Raises:
      ValidationError: The frame has none of the known shapes.
    """
    try:
      frame = json.loads(msg, parse_float=Decimal)
      return self.route(frame['event'], frame)
    except (ValueError, KeyError, TypeError) as e:
      raise ValidationError(f'Unexpected frame: {msg!r}') from e

  def route(self, event: str, frame: Any) -> Subscription[Any] | None:
    """Route one decoded frame by its event."""
    match event:
      case 'bts:error' if self.lock.locked():
        self.replies.put_nowait(validator(Rejected).python(frame))
      case 'bts:subscription_succeeded' | 'bts:unsubscription_succeeded' if (
        self.lock.locked()
      ):
        self.replies.put_nowait(validator(Done).python(frame))
      case str() if event.startswith('bts:'):
        logger.warning('Notice from Bitstamp: %s', frame)
      case _:
        return {'channel': frame['channel'], 'notification': frame}

  async def request_subscription(self, channel: str, params: str | None = None) -> Done:
    """Subscribe to one channel, with a token as `params` if it is private."""
    data = {'channel': channel}
    if params is not None:
      data['auth'] = params
    return await self.change_subscription('bts:subscribe', data)

  async def request_unsubscription(
    self, channel: str, params: str | None = None
  ) -> Done:
    """Unsubscribe from one channel."""
    return await self.change_subscription('bts:unsubscribe', {'channel': channel})

  async def change_subscription(
    self, event: Literal['bts:subscribe', 'bts:unsubscribe'], data: dict[str, str]
  ) -> Done:
    """Subscribe or unsubscribe.

    Raises:
      AuthError: The channel is private and Bitstamp rejected the token.
      BadRequest: Bitstamp rejected the request.
      ApiError: The reply is for another request.
    """
    reply = await self.request({'event': event, 'data': data})
    if reply['event'] == 'bts:error':
      code, message = reply['data']['code'], reply['data']['message']
      if code == UNAUTHORIZED:
        raise AuthError(message, data['channel'], code=code)
      else:
        raise BadRequest(message, data['channel'], code=code)
    elif (reply['event'], reply['channel']) != (CONFIRMATIONS[event], data['channel']):
      raise ApiError(f'Expected a reply to {event} for {data["channel"]}', reply)
    else:
      return reply


@dataclass(kw_only=True)
class SocketStreamClient(StreamClient):
  """Subscribes to channels, fetching a token for the private ones."""

  socket: BitstampSocket | None
  """`None` where Bitstamp has no known WebSocket."""
  http: RpcClient
  """Where the tokens come from."""
  validate: bool = True
  """Whether to validate messages, unless a call says otherwise."""

  async def __aenter__(self) -> Self:
    """Let the socket connect on first use."""
    if self.socket is not None:
      await self.socket.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    """Close the socket, if it is open."""
    if self.socket is not None:
      await self.socket.__aexit__(exc_type, exc_value, traceback)

  def subscribe(
    self,
    channel: str,
    *,
    meta: StreamMeta,
    response_type: type[T] | UnionType,
    validate: bool | None = None,
  ) -> StreamManager[T, Any, Any]:
    """Subscribe to one channel. See `StreamEndpoint.subscribe`.

    Raises:
      LogicError: The client uses the sandbox, which has no known WebSocket.
    """
    if (socket := self.socket) is None:
      raise LogicError("Bitstamp's sandbox has no known WebSocket.")

    async def connect() -> Stream[Any, Any, Any]:
      """Subscribe, with a new token if the channel is private, since one lasts 60 seconds."""
      if meta.get('public'):
        return await socket.subscribe(channel)
      else:
        exits = socket.exits
        try:
          token = await self.http.request(
            method='POST',
            path='/api/v2/websockets_token/',
            meta={},
            response_type=WebsocketToken,
            validate=True,
          )
        except ValidationError:
          # The original names its input, which may hold the token.
          raise ValidationError('Bitstamp sent a malformed WebSocket token.') from None
        if socket.exits != exits:
          raise NetworkError('The client was closed while subscribing.')
        private = f'private-{channel}-{token["user_id"]}'
        return await socket.subscribe(private, token['token'])

    manager = StreamManager(connect=connect)
    if self.validate if validate is None else validate:
      return manager.map(validator(cast(type[T], response_type)).python)
    else:
      return manager
