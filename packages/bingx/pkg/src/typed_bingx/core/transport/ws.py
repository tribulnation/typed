"""WebSocket transport: subscriptions, heartbeats and listen keys."""

from typing_extensions import Any, Literal
from dataclasses import dataclass, field
from datetime import timedelta
import asyncio
import gzip
import json
import logging
import time
import zlib

from websockets import ClientConnection
from websockets.exceptions import WebSocketException
from websockets.protocol import State

from typed_core.exceptions import Error, NetworkError
from typed_core.validation import TypedDict, validator
from typed_core.ws import StreamsRpc
from typed_core.ws.socket import Context
from typed_core.ws.streams_rpc import Message

from ..envelope import decode, error
from .http import LISTEN_KEY_PATH, HttpTransport

logger = logging.getLogger(__name__)

RENEW_INTERVAL = timedelta(minutes=10)
"""How often to extend a listen key, which lasts 60 minutes."""
SILENCE = timedelta(seconds=75)
"""How long a connection can bring nothing. Once something is subscribed, BingX
pings every 30 seconds or less."""

EVENT_CHANNELS = {
  'TRADE_UPDATE': 'ORDER_TRADE_UPDATE',
  'SNAPSHOT': 'ACCOUNT_CONFIG_UPDATE',
}
"""The events documented as part of another event's channel."""


class ListenKey(TypedDict):
  """The account's listen key."""

  listenKey: str


@dataclass
class PublicSocket(StreamsRpc[dict[str, str], Any, Any, None, Any, Any]):
  """The public channels of one product.

  Connects on first use. A dropped connection fails its streams with `NetworkError`, and the
  next subscription opens another one.
  """

  ping_interval: timedelta = field(kw_only=True, default=timedelta(seconds=5))
  """How often to answer the pings received. USDT-M perpetuals close a connection that owes a
  pong for 30 seconds."""
  pong: str | None = field(default=None, init=False, repr=False)
  """Answer to the last ping, until it is sent."""
  heard_at: float = field(default=0, init=False, repr=False)
  """When the last message arrived, on the monotonic clock."""
  turn: asyncio.Lock = field(default_factory=asyncio.Lock, init=False, repr=False)
  """Held by the subscription in progress. Some errors do not say which request they answer,
  so there is only one at a time."""

  async def force_open(self) -> Context:
    """Connect, owing no pong and without WebSocket pings.

    Spot and Coin-M cut quiet connections that send them.
    """
    self.pong = None
    self.heard_at = time.monotonic()
    ctx = await super().force_open()
    if ctx.ws.keepalive_task is not None:
      ctx.ws.keepalive_task.cancel()
    return ctx

  async def ping(self, ws: ClientConnection):
    """Answer the last ping, if there is one.

    Raises:
      NetworkError: Nothing arrived for `SILENCE`, so the connection is dead.
    """
    if time.monotonic() - self.heard_at > SILENCE.total_seconds():
      raise NetworkError(f'BingX sent nothing for {SILENCE}')
    if self.pong is not None:
      pong, self.pong = self.pong, None
      await ws.send(pong)

  def on_msg(self, msg: str | bytes):
    """Deliver one message.

    Raises:
      NetworkError: It cannot be read. That ends the connection, since it may have been the
        reply or the push that somebody waits for.
    """
    self.heard_at = time.monotonic()
    try:
      super().on_msg(msg)
    except (
      AttributeError,
      LookupError,
      TypeError,
      ValueError,
      # Broken gzip.
      EOFError,
      OSError,
      zlib.error,
    ) as e:
      raise NetworkError('BingX sent a message that cannot be read') from e

  async def rpc_send(self, id: int, req: dict[str, str], /):
    """Send one request."""
    ws = await self.ws
    try:
      await ws.send(json.dumps({'id': str(id), **req}))
    except WebSocketException as e:
      raise NetworkError('Error sending message') from e

  async def change_subscription(
    self, action: Literal['sub', 'unsub'], channel: str
  ) -> Any:
    """Subscribe or unsubscribe, and return the acknowledgement.

    Raises:
      ApiError: BingX rejected it.
      NetworkError: The connection dropped or no reply arrived in time.
    """
    async with self.turn:
      try:
        reply = await asyncio.wait_for(
          self.rpc_request({'reqType': action, 'dataType': channel}),
          self.timeout.total_seconds(),
        )
      except asyncio.TimeoutError as e:
        raise NetworkError(f'No reply to {action!r} in {self.timeout}') from e
    if reply['code'] != 0:
      raise error(reply['code'], reply['msg'])
    return reply

  async def request_subscription(self, channel: str, params: None = None) -> Any:
    """Subscribe to a channel."""
    return await self.change_subscription('sub', channel)

  async def request_unsubscription(self, channel: str, params: None = None) -> Any:
    """Unsubscribe from a channel."""
    return await self.change_subscription('unsub', channel)

  def parse_msg(self, msg: str | bytes, /) -> Message[Any, Any] | None:
    """Route one incoming message."""
    text = gzip.decompress(msg).decode() if isinstance(msg, bytes) else msg
    if text == 'Ping':
      self.pong = 'Pong'
      return
    frame = decode(text)
    if 'ping' in frame:
      self.pong = json.dumps({'pong': frame['ping'], 'time': frame['time']})
    elif channel := self.channel_of(frame):
      return {'kind': 'subscription', 'channel': channel, 'notification': frame}
    elif (id := frame.get('id') or next(iter(self.replies), None)) is not None:
      return {'kind': 'response', 'id': int(id), 'response': frame}
    else:
      # Without its values, which can be account data.
      logger.warning('Message from BingX that answers no request: %s', sorted(frame))

  def channel_of(self, frame: Any) -> str | None:
    """The channel of a push; nothing for a reply, whose `dataType` is empty or missing."""
    return frame.get('dataType')


@dataclass
class PrivateSocket(PublicSocket):
  """The account events of one product.

  Creates the listen key when it connects, and extends it for as long as it is connected.
  """

  url: str = field(repr=False)
  """Has the listen key while it connects."""
  http: HttpTransport = field(kw_only=True)
  """Creates and extends the listen key."""
  subscribes: bool = field(kw_only=True)
  """Whether channels need a subscription. Otherwise BingX pushes every event."""
  listen_key: str = field(default='', init=False, repr=False)
  renew_at: float = field(default=0, init=False, repr=False)
  """When to extend the listen key, on the monotonic clock."""

  async def current_listen_key(self) -> str:
    """The account's listen key. BingX extends the one it has, or creates another."""
    reply = await self.http.request('POST', LISTEN_KEY_PATH)
    return validator(ListenKey).python(reply)['listenKey']

  async def force_open(self) -> Context:
    """Connect with a listen key.

    Closing a connection does not delete the key: that would end the account's other
    connections, which share it.

    Raises:
      AuthError: The client has no credentials, or BingX rejected them.
      NetworkError: Connecting failed.
    """
    self.listen_key = await self.current_listen_key()
    self.renew_at = time.monotonic() + RENEW_INTERVAL.total_seconds()
    url = self.url
    self.url = f'{url}?listenKey={self.listen_key}'
    try:
      return await super().force_open()
    except NetworkError as e:
      # The original message has the listen key in it.
      raise NetworkError(f'Failed to connect to {url}') from e.__cause__
    finally:
      self.url = url

  async def ping(self, ws: ClientConnection):
    """Answer the last ping, and extend the listen key when it is time.

    Raises:
      NetworkError: The connection is dead, or the listen key expired.
    """
    await super().ping(ws)
    if ws.state is State.OPEN and time.monotonic() >= self.renew_at:
      self.renew_at = time.monotonic() + RENEW_INTERVAL.total_seconds()
      try:
        # Not `PUT`, which would put the key in a URL that httpx logs.
        listen_key = await self.current_listen_key()
      except Error as e:
        logger.warning('Could not extend the listen key: %s', e)
        return
      if listen_key != self.listen_key:
        raise NetworkError('The listen key expired')

  async def request_subscription(self, channel: str, params: None = None) -> Any:
    """Subscribe to a channel, if the product needs it."""
    if self.subscribes:
      return await super().request_subscription(channel)

  async def request_unsubscription(self, channel: str, params: None = None) -> Any:
    """Unsubscribe from a channel, if the product needs it."""
    if self.subscribes:
      return await super().request_unsubscription(channel)

  def channel_of(self, frame: Any) -> str | None:
    """The channel of an event.

    Raises:
      NetworkError: The listen key expired, so BingX sends no more events.
    """
    event = super().channel_of(frame) or frame.get('e')
    if event in ('listenKeyExpired', 'public.listenKeyExpired'):
      raise NetworkError('The listen key expired')
    return EVENT_CHANNELS.get(event, event)
