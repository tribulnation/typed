"""WebSocket transport: one connection for every channel.

A client with an API key logs in as it connects. An error names neither the request nor the
channel it answers, so requests go out one at a time, each waiting for its reply.

Ondo Perps closes a connection that has been silent for 180 seconds. When a connection ends,
its streams raise `NetworkError`; subscribe again to continue.
"""

from typing_extensions import Any, Coroutine, Mapping, NoReturn, Self, TypeVar
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal, InvalidOperation
import asyncio
import json
import logging

import websockets

from typed_core.util import Stream, StreamManager
from typed_core.validation import validator
from typed_core.ws import SerialReplies, Streams
from typed_core.ws.socket import Context
from typed_core.ws.streams import Subscription as Push

from ..auth import ApiKey
from ..endpoint.stream import StreamClient
from ..exc import AuthError, BadRequest, NetworkError, RateLimited

T = TypeVar('T')

logger = logging.getLogger(__name__)

Frame = dict[str, Any]
"""One decoded WebSocket message."""

PING_INTERVAL = timedelta(seconds=5)
"""How often the client pings. Short, because its pings are what holds the dead man's switch
back: a switch set to more than this fires only if the client or its connection dies."""

BOOK_PARAMS = ('limit', 'depthLevels')
"""Parameters that each update of a book repeats."""


def book_kind(params: Mapping[str, Any]) -> tuple[Decimal, ...]:
  """What kind of book a subscription or an update is of, as numbers: the venue repeats 0.10
  as 0.1, and leaves a zero out.

  Raises:
    BadRequest: One is not a number.
  """
  try:
    return tuple(Decimal(params.get(name) or 0) for name in BOOK_PARAMS)
  except InvalidOperation:
    raise BadRequest(f'Invalid request, not sent: {dict(params)}') from None


@dataclass
class Subscription:
  """One subscription to a channel."""

  channel: str
  params: Mapping[str, Any]
  """Its parameters. Without `markets` it covers all of them."""
  kind: tuple[Decimal, ...]
  """What kind of book it is of (see `book_kind`)."""

  @property
  def key(self) -> str:
    """Its local name."""
    return json.dumps([self.channel, self.params], sort_keys=True)

  def overlaps(self, other: Self) -> bool:
    """Whether some update could belong to both."""
    mine, theirs = self.params.get('markets'), other.params.get('markets')
    return (
      self.channel == other.channel
      and self.kind == other.kind
      and (mine is None or theirs is None or not set(mine).isdisjoint(theirs))
    )

  def covers(self, frame: Frame) -> bool:
    """Whether an update belongs to it."""
    data = frame.get('data')
    row = data[0] if isinstance(data, list) and data else data
    if self.channel != frame.get('channel'):
      return False
    elif not isinstance(row, dict):
      return True
    else:
      market = row.get('market', row.get('m'))
      markets = self.params.get('markets')
      return (
        markets is None or market is None or market in markets
      ) and self.kind == book_kind(row)


def decode(msg: str | bytes) -> Frame:
  """One message; empty if it is not a JSON object."""
  try:
    frame = json.loads(msg, parse_float=Decimal)
  except ValueError:
    return {}
  return frame if isinstance(frame, dict) else {}


def raise_error(frame: Frame) -> NoReturn:
  """Raise the exception for a refused request.

  Raises:
    AuthError: The channel needs a login.
    RateLimited: The account has too many connections.
    BadRequest: Anything else.
  """
  message = frame.get('msg')
  if message == 'login required':
    raise AuthError(message, frame)
  elif message == 'account already has too many connections':
    raise RateLimited(message, frame)
  else:
    raise BadRequest(message, frame)


@dataclass
class SocketConnection(
  SerialReplies[Frame], Streams[Frame, Subscription, Frame, Frame | None]
):
  """The one physical connection."""

  api_key: ApiKey | None = field(kw_only=True)
  """Logs in, if there is one."""
  ping_interval: timedelta = field(kw_only=True, default=PING_INTERVAL)
  opened: dict[str, Subscription] = field(default_factory=dict, init=False, repr=False)
  """Every subscription open on the server, by `key`. A stream that stops being read without
  being closed leaves its own behind."""

  async def force_open(self) -> Context:
    """Connect, and log in if there is an API key.

    Raises:
      AuthError: Ondo Perps rejected the API key.
      RateLimited: The account has too many connections.
    """
    ctx = await super().force_open()
    if self.api_key is not None:
      try:
        async with self.lock:
          await self.exchange({'op': 'login', 'args': self.api_key.login()}, ctx)
      except BaseException as error:
        await self.close(ctx)
        if isinstance(error, BadRequest):
          raise AuthError(*error.args) from None
        raise
    return ctx

  def connection_closed(self, ctx: Context):
    """Forget the closed connection's subscriptions."""
    self.opened.clear()
    super().connection_closed(ctx)

  async def ping(self, ws: websockets.ClientConnection):
    """Send Ondo Perps' own ping: it ignores the protocol's."""
    await ws.send('{"op":"ping"}')

  async def send(self, msg: object):
    """Write one JSON message."""
    ws = await self.ws
    await ws.send(json.dumps(msg))

  def parse_msg(self, msg: str | bytes) -> Push[Frame] | None:
    """Route an update to its subscription, and any reply to the request waiting for it."""
    frame = decode(msg)
    match frame.get('type'):
      case 'update':
        return {'channel': self.update_key(frame), 'notification': frame}
      case 'subscribed' | 'unsubscribed' | 'loggedIn' | 'error' if self.lock.locked():
        self.replies.put_nowait(frame)
      case 'pong':
        pass
      case _:
        logger.warning('Dropped an unexpected message: %s', msg)

  async def exchange(self, request: Mapping[str, Any], ctx: Context) -> Frame:
    """Send one request and return its reply, holding the lock.

    Raises:
      ApiError: It was refused (see `raise_error`).
      NetworkError: No reply came in time. The connection is closed.
    """

    async def answer() -> Frame:
      """Send it, and wait for the next reply."""
      await self.send(request)
      return await asyncio.wait_for(self.replies.get(), self.timeout.total_seconds())

    try:
      reply = await self.wait(answer(), ctx=ctx)
    except asyncio.TimeoutError:
      ctx.ws.transport.abort()
      raise NetworkError(f'No reply to {request["op"]!r} in {self.timeout}') from None
    if reply['type'] == 'error':
      raise_error(reply)
    return reply

  async def finish(self, work: Coroutine[Any, Any, T]) -> T:
    """Run `work` to its end even if the caller is cancelled, so that no reply is left to
    answer the next request."""
    task = asyncio.create_task(work)
    task.add_done_callback(lambda done: done.cancelled() or done.exception())
    return await asyncio.shield(task)

  def update_key(self, frame: Frame) -> str:
    """The key of the subscription an update belongs to."""
    for key, subscription in self.opened.items():
      if subscription.covers(frame):
        return key
    return ''

  async def request_subscription(
    self, channel: str, params: Subscription | None = None
  ) -> Frame:
    """Subscribe. Cancelled before its turn it sends nothing; cancelled later, it
    unsubscribes again.

    Raises:
      RuntimeError: An open stream already covers some of the same updates.
    """
    assert params is not None
    ctx = await self.ctx
    await self.lock.acquire()
    try:
      return await self.finish(self.start(params, ctx))
    except asyncio.CancelledError:
      await self.request_unsubscription(channel, params)
      raise

  async def start(self, params: Subscription, ctx: Context) -> Frame:
    """Subscribe, after ending what an abandoned stream left open and would mix with it.
    Holds the lock already, and releases it."""
    try:
      for key, old in list(self.opened.items()):
        if old.overlaps(params):
          if key != params.key and key in self.subscriptions:
            raise RuntimeError(
              f'Already subscribed to {params.channel!r}: close that stream first'
            )
          await self.stop(old, ctx)
      self.opened[params.key] = params
      request = {'op': 'subscribe', 'channel': params.channel, **params.params}
      try:
        return await self.exchange(request, ctx)
      except Exception:
        self.opened.pop(params.key, None)
        raise
    finally:
      self.lock.release()

  async def request_unsubscription(
    self, channel: str, params: Subscription | None = None
  ) -> Frame | None:
    """Unsubscribe, even if cancelled."""
    assert params is not None
    ctx = await self.ctx

    async def run() -> Frame | None:
      """Wait for its turn, and unsubscribe."""
      async with self.lock:
        return await self.stop(params, ctx)

    return await self.finish(run())

  async def stop(self, params: Subscription, ctx: Context) -> Frame | None:
    """Unsubscribe, unless a newer stream has taken the subscription over, holding the
    lock."""
    if self.opened.get(params.key) is params:
      del self.opened[params.key]
      request = {'op': 'unsubscribe', 'channel': params.channel, **params.params}
      # Refused here, though a subscription to the dead man's switch needs it.
      request.pop('timeout_seconds', None)
      return await self.exchange(request, ctx)


@dataclass(kw_only=True)
class SocketStreamClient(StreamClient):
  """Streams client: owns the connection, and validates each update."""

  socket: SocketConnection
  """The connection."""
  validate: bool = True
  """Validate updates by default."""

  async def __aenter__(self) -> Self:
    """Take ownership of the connection; it opens on first use."""
    await self.socket.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    """Close the connection, ending every stream on it."""
    await self.socket.__aexit__(exc_type, exc_value, traceback)

  def subscribe(
    self,
    channel: str,
    params: Mapping[str, Any],
    *,
    validator: validator[T],
    validate: bool | None = None,
  ) -> StreamManager[T, Any, Any]:
    """Subscribe to one channel (see `StreamClient.subscribe`)."""
    kind = book_kind(params)
    should_validate = self.validate if validate is None else validate

    def deliver(update: Frame) -> T:
      """Validate one update, unless validation is off."""
      if should_validate:
        return validator.python(update)
      else:
        # Whatever came, as the caller asked.
        return update  # type: ignore[return-value]

    async def connect() -> Stream[Frame, Any, Any]:
      """Open a subscription of its own each time, so that closing one leaves the next."""
      subscription = Subscription(channel, params, kind)
      try:
        return await self.socket.subscribe(subscription.key, subscription)
      except asyncio.CancelledError:
        # Accepted just as the caller gave up: nobody else is left to close it.
        if self.socket.opened.get(subscription.key) is subscription:
          with suppress(Exception):
            await self.socket.finish(
              self.socket.request_unsubscription(channel, subscription)
            )
        raise

    return StreamManager(connect).map(deliver)
