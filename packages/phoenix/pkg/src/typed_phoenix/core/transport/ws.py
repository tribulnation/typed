"""The WebSocket transport.

A login travels in the opening handshake, so the channels that need one have a connection of
their own, and the public ones keep theirs. A third one is for `StreamMeta.whole`.

Subscriptions go out one at a time: when Phoenix cannot read one, its error does not say
which. When a connection drops, its streams raise `NetworkError`; subscribe again to continue.
"""

from typing_extensions import Any, Callable, Literal, Mapping, Self, TypeVar
from dataclasses import dataclass, field
from decimal import Decimal
import asyncio
import json
import logging

from websockets.exceptions import InvalidStatus

from typed_core.util import StreamManager
from typed_core.validation import validator
from typed_core.ws import Streams, streams

from ..auth import Session
from ..endpoint.stream import StreamClient, StreamMeta
from ..envelope import raise_ws_error
from ..exc import AuthError, NetworkError

T = TypeVar('T')

logger = logging.getLogger(__name__)

Frame = dict[str, Any]
"""One WebSocket message."""
Subscription = Mapping[str, Any]
"""One subscription, as sent: its `channel` and parameters."""


def stream_key(channel: str, values: Mapping[str, Any]) -> str:
  """The local name of a subscription, from its channel and the parameters that messages
  repeat. Case, order and omitted defaults do not matter: Phoenix ignores them too."""

  def normalize(value: Any) -> str:
    """One value, written the same way for equal subscriptions."""
    items = value if isinstance(value, list) else [value]
    return ','.join(sorted({str(item).casefold() for item in items}))

  return '&'.join(
    [channel, *(f'{name}={normalize(v)}' for name, v in values.items() if v)]
  )


def message_key(channel: str, route: Mapping[str, str]) -> Callable[[Frame], str]:
  """How to find the subscription a message belongs to (see `StreamMeta.route`)."""

  def key(frame: Frame) -> str:
    """The `stream_key` of one message."""
    values = {name: frame.get(field) for name, field in route.items()}
    return stream_key(channel, values)

  return key


@dataclass
class Pending:
  """The request in flight."""

  status: Literal['subscribed', 'unsubscribed']
  """What confirms it."""
  subscription: Subscription
  reply: asyncio.Future[Frame] = field(default_factory=asyncio.Future)

  def answered_by(self, frame: Frame) -> bool:
    """Whether `frame` answers it. An error without a subscription answers whatever is in
    flight."""
    echo = frame.get('subscription')
    if frame['channel'] == 'error' and echo is None:
      return True
    return (
      frame['channel'] == 'error' or frame.get('status') == self.status
    ) and same_subscription(echo, self.subscription)


def same_subscription(echo: Any, sent: Subscription) -> bool:
  """Whether Phoenix repeats the subscription `sent`. It can add defaults."""
  return isinstance(echo, dict) and all(
    stream_key('', {name: echo.get(name)}) == stream_key('', {name: value})
    for name, value in sent.items()
  )


@dataclass
class SocketConnection(Streams[Frame, Subscription, Frame, Frame]):
  """One connection."""

  max_size: int | None = field(kw_only=True, default=None)
  """The JSON snapshot of the exchange is over half a megabyte, and grows."""
  pending: Pending | None = field(default=None, init=False, repr=False)
  requesting: asyncio.Lock = field(default_factory=asyncio.Lock, init=False, repr=False)
  """Held while a request waits for its reply."""

  def parse_msg(self, msg: str | bytes) -> streams.Subscription[Frame] | None:
    """Give a reply to the request in flight, and route anything else by its channel."""
    try:
      frame = json.loads(msg, parse_float=Decimal)
      channel = frame['channel']
    except (ValueError, KeyError, TypeError):
      logger.warning('Dropped an unreadable message: %r', msg[:200])
    else:
      if channel not in ('subscriptionStatus', 'error'):
        return {'channel': channel, 'notification': frame}
      elif self.pending is not None and self.pending.answered_by(frame):
        if not self.pending.reply.done():
          self.pending.reply.set_result(frame)
      elif channel == 'error':
        logger.warning('Phoenix sent an error: %s', frame)

  async def exchange(
    self,
    type: Literal['subscribe', 'unsubscribe'],
    status: Literal['subscribed', 'unsubscribed'],
    subscription: Subscription,
  ) -> Frame:
    """Send one request and return its confirmation.

    Raises:
      ApiError: Phoenix refused it (see `raise_ws_error`).
      NetworkError: No reply came in time.
    """
    async with self.requesting:
      self.pending = Pending(status, subscription)
      try:
        ws = await self.ws
        await ws.send(json.dumps({'type': type, 'subscription': subscription}))
        reply = await asyncio.wait_for(self.pending.reply, self.timeout.total_seconds())
      except asyncio.TimeoutError:
        raise NetworkError(f'No reply to {type} {subscription["channel"]}') from None
      finally:
        self.pending = None
    if reply['channel'] == 'error':
      raise_ws_error(reply)
    return reply

  async def request_subscription(
    self, channel: str, params: Subscription | None = None
  ) -> Frame:
    """Subscribe; `params` is the whole subscription."""
    assert params is not None
    return await self.exchange('subscribe', 'subscribed', params)

  async def request_unsubscription(
    self, channel: str, params: Subscription | None = None
  ) -> Frame:
    """Unsubscribe; `params` is the whole subscription."""
    assert params is not None
    return await self.exchange('unsubscribe', 'unsubscribed', params)


@dataclass
class SessionConnection(SocketConnection):
  """A logged-in connection."""

  session: Session = field(kw_only=True)

  async def force_open(self):
    """Log in and connect, and once more if the token is refused.

    Raises:
      AuthError: The client has no key, or Phoenix refused the login.
      NetworkError: Phoenix could not be reached.
    """
    self.headers = await self.session.login()
    try:
      return await super().force_open()
    except NetworkError as error:
      if not refused(error):
        raise
    self.session.forget(self.headers)
    self.headers = await self.session.login()
    try:
      return await super().force_open()
    except NetworkError as error:
      if refused(error):
        raise AuthError('Phoenix refused the login of the WebSocket') from error
      raise


def refused(error: NetworkError) -> bool:
  """Whether the opening handshake was answered with a `401`."""
  cause = error.__cause__
  return isinstance(cause, InvalidStatus) and cause.response.status_code == 401


@dataclass(kw_only=True)
class SocketStreamClient(StreamClient):
  """The streams, over a connection for each kind of channel. Each opens on first use."""

  public: SocketConnection
  whole: SocketConnection
  private: SessionConnection
  validate: bool = True
  """Validate messages by default."""

  async def __aenter__(self) -> Self:
    """Take ownership of the connections; each opens on first use."""
    await self.public.__aenter__()
    await self.whole.__aenter__()
    await self.private.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    """Close every connection, ending every stream."""
    try:
      await self.public.__aexit__(exc_type, exc_value, traceback)
    finally:
      try:
        await self.whole.__aexit__(exc_type, exc_value, traceback)
      finally:
        await self.private.__aexit__(exc_type, exc_value, traceback)

  def subscribe(
    self,
    channel: str,
    params: Mapping[str, Any],
    *,
    meta: StreamMeta,
    validator: validator[T],
    validate: bool | None = None,
  ) -> StreamManager[T, Any, Any]:
    """Subscribe to one channel (see `StreamClient.subscribe`)."""
    should_validate = self.validate if validate is None else validate

    def deliver(frame: Any) -> T:
      """Validate one message, unless validation is off."""
      return validator.python(frame) if should_validate else frame

    push, route = meta.get('push', channel), meta.get('route', {})
    if 'auth' in meta:
      connection = self.private
    elif meta.get('whole') and not params.keys() & route.keys():
      connection, route = self.whole, {}
    else:
      connection = self.public
    return connection.subscribe(
      stream_key(push, {name: params.get(name) for name in route}),
      {'channel': channel, **params},
      request_channel=push,
      message_key=message_key(push, route),
    ).map(deliver)
