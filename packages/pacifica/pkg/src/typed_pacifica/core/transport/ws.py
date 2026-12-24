"""WebSocket transport: one connection for every subscription and trading operation.

Trading operations carry an `id` their reply repeats. Subscribe and unsubscribe do not: an
acknowledgement repeats the request's parameters, but an error has nothing to match it by.
They go out one at a time, so an error without an `id` belongs to the one in flight, and
each keeps its turn until it is answered, even if its caller stops waiting.

Pacifica closes a connection after 60 seconds without a message, and after 24 hours in any
case. Every stream then raises `NetworkError`; subscribe again to continue.
"""

from typing_extensions import Any, Callable, Coroutine, Literal, Mapping, Self, TypeVar
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal
from uuid import UUID
import asyncio
import json
import logging

import websockets

from typed_core.util import StreamManager
from typed_core.validation import validator
from typed_core.ws import StreamsRpc
from typed_core.ws.socket import Context
from typed_core.ws.streams_rpc import Message

from ..auth import Credentials, normalize_address
from ..endpoint.stream import StreamClient, StreamMeta
from ..envelope import raise_rest_error, raise_ws_error
from ..exc import NetworkError

T = TypeVar('T')

logger = logging.getLogger(__name__)

Frame = dict[str, Any]
"""One decoded WebSocket message."""
Method = Literal['subscribe', 'unsubscribe']


@dataclass(frozen=True)
class Subscription:
  """One subscription."""

  key: str
  """Its local name (see `stream_key`)."""
  source: str
  """Pacifica's channel name."""
  params: tuple[tuple[str, Any], ...]
  """Its other parameters."""


PING_INTERVAL = timedelta(seconds=30)
"""Half of the silence Pacifica allows before it closes the connection."""
ID_MASK = 2**62 - 1
"""The low bits of a UUID, below its version and variant."""


def request_uuid(id: int) -> str:
  """Pacifica only takes full UUIDs as request ids: `id` written as one."""
  return str(UUID(int=id, version=4))


def request_id(uuid: str) -> int:
  """The `id` a `request_uuid` was made from."""
  return UUID(uuid).int & ID_MASK


@dataclass
class Pending:
  """The subscribe or unsubscribe request in flight."""

  method: Method
  source: str
  reply: asyncio.Future[Frame] = field(default_factory=asyncio.Future)

  def answered_by(self, frame: Frame) -> bool:
    """Whether `frame` is its acknowledgement, or an error, which names no request."""
    if frame.get('channel') == self.method:
      return frame['data'].get('source') == self.source
    else:
      return 'code' in frame


@dataclass
class SocketConnection(
  StreamsRpc[Mapping[str, Any], Frame, Frame, Subscription, Frame, Frame]
):
  """The one physical connection."""

  ping_interval: timedelta = field(kw_only=True, default=PING_INTERVAL)
  pending: Pending | None = field(default=None, init=False, repr=False)
  subscribing: asyncio.Lock = field(
    default_factory=asyncio.Lock, init=False, repr=False
  )
  """Held while a subscribe or unsubscribe waits for its reply."""
  active: set[Subscription] = field(default_factory=set, init=False, repr=False)
  """Every subscription open on the connection. A stream can stop reading without ending its
  own; where pushes do not tell subscriptions apart, they would reach the next stream.
  """

  def connection_closed(self, ctx: Context):
    """Forget the closed connection's subscriptions."""
    self.active.clear()
    super().connection_closed(ctx)

  async def ping(self, ws: websockets.ClientConnection):
    """Send Pacifica's own ping, which counts as activity."""
    await ws.send('{"method":"ping"}')

  async def send(self, msg: Mapping[str, Any]):
    """Write one JSON message."""
    ws = await self.ws
    await ws.send(json.dumps(msg, ensure_ascii=False))

  async def rpc_send(self, id: int, req: Mapping[str, Any], /):
    """Write one trading operation."""
    await self.send({'id': request_uuid(id), 'params': req})

  def parse_msg(self, msg: str | bytes, /) -> Message[Frame, Frame] | None:
    """Route a trading reply by `id`, a push by `channel`, and anything that answers the
    subscribe or unsubscribe in flight to it.
    """
    try:
      frame = json.loads(msg, parse_float=Decimal)
      uuid = frame.get('id')
      id = request_id(uuid) if uuid is not None else None
    except ValueError:
      logger.warning('Dropped an unreadable message: %r', msg)
    else:
      if id is not None:
        return {'kind': 'response', 'id': id, 'response': frame}
      elif (pending := self.pending) is not None and pending.answered_by(frame):
        if not pending.reply.done():
          pending.reply.set_result(frame)
      elif 'channel' in frame:
        return {
          'kind': 'subscription',
          'channel': frame['channel'],
          'notification': frame,
        }

  async def operate(self, operation: str, body: Mapping[str, Any]) -> Any:
    """Send one signed trading operation and return its reply's `data`.

    Raises:
      ApiError: The operation failed (see `raise_ws_error`).
      NetworkError: No reply came in time, or the connection dropped. It may have run.
    """
    try:
      reply = await asyncio.wait_for(
        self.rpc_request({operation: body}), self.timeout.total_seconds()
      )
    except asyncio.TimeoutError:
      raise NetworkError(f'No reply to {operation}: it may have run') from None
    if reply['code'] != 200:
      raise_ws_error(reply)
    return reply.get('data')

  async def exchange(self, method: Method, subscription: Subscription) -> Frame:
    """Send a subscribe or unsubscribe and return its acknowledgement. Call it holding
    `subscribing`.

    Raises:
      ApiError: It was refused (see `raise_ws_error`).
      NetworkError: No reply came in time. The connection is closed, since a late reply
        would answer the next request.
    """
    source = subscription.source
    self.pending = Pending(method, source)
    try:
      await self.send(
        {'method': method, 'params': {'source': source, **dict(subscription.params)}}
      )
      reply = await asyncio.wait_for(
        self.wait(self.pending.reply), self.timeout.total_seconds()
      )
    except asyncio.TimeoutError:
      await self.close(await self.ctx)
      raise NetworkError(f'No reply to {method} {source}') from None
    finally:
      self.pending = None
    if 'code' in reply:
      raise_ws_error(reply)
    return reply['data']

  async def subscribe_source(self, subscription: Subscription) -> Frame:
    """Subscribe, after ending what is still open under the same key: no stream reads it
    any more, or this one would have been refused.
    """
    async with self.subscribing:
      for old in [old for old in self.active if old.key == subscription.key]:
        await self.exchange('unsubscribe', old)
        self.active.discard(old)
      # What an old one pushed until now may have gone to the new one's stream.
      queue = self.subscriptions.get(subscription.key)
      while queue is not None and not queue.empty():
        queue.get_nowait()
      reply = await self.exchange('subscribe', subscription)
      self.active.add(subscription)
      return reply

  async def unsubscribe_source(self, subscription: Subscription) -> Frame:
    """Unsubscribe."""
    async with self.subscribing:
      reply = await self.exchange('unsubscribe', subscription)
      self.active.discard(subscription)
      return reply

  async def request_subscription(
    self, channel: str, params: Subscription | None = None
  ) -> Frame:
    """Subscribe; `params` is the whole subscription."""
    assert params is not None
    return await finish(self.subscribe_source(params))

  async def request_unsubscription(
    self, channel: str, params: Subscription | None = None
  ) -> Frame:
    """Unsubscribe; `params` is the whole subscription."""
    assert params is not None
    return await finish(self.unsubscribe_source(params))


async def finish(work: Coroutine[Any, Any, T]) -> T:
  """Await `work`, letting it run to its end even if the caller is cancelled."""
  task = asyncio.ensure_future(work)
  task.add_done_callback(lambda task: task.cancelled() or task.exception())
  await asyncio.wait([task])
  return task.result()


def stream_key(channel: str, values: list[Any]) -> str:
  """The local name of one subscription to `channel`."""
  return ':'.join([channel, *(str(normalize_address(value)) for value in values)])


def message_key(channel: str, fields: list[str]) -> Callable[[Frame], str]:
  """How to find the subscription a push to `channel` belongs to.

  Args:
    channel: Channel name.
    fields: The message fields that repeat the subscription's parameters.
  """

  def key(frame: Frame) -> str:
    """The `stream_key` of one push, read from the first row of a list. An empty list is
    delivered on a channel without a route, and dropped on one with it.
    """
    data = frame['data']
    row = data[0] if isinstance(data, list) and data else data
    values = [row.get(field) for field in fields] if isinstance(row, dict) else []
    return stream_key(channel, values)

  return key


def payload(frame: Frame, *, whole: bool) -> Any:
  """What a push delivers: its `data`, or all of it. An error sent in place of the data
  ends the stream; unsubscribe, or leave its `async with`, before subscribing again.

  Raises:
    ApiError: Pacifica sent an error in place of the data (see `raise_rest_error`).
  """
  data = frame['data']
  if isinstance(data, dict) and 'error_id' in data:
    raise_rest_error(data['code'], data)
  return frame if whole else data


@dataclass(kw_only=True)
class SocketStreamClient(StreamClient):
  """Streams client: owns the connection, and unwraps and validates each message."""

  socket: SocketConnection
  """The connection, shared with the API client's trading operations."""
  credentials: Credentials
  """Where an omitted `account` comes from."""
  validate: bool = True
  """Validate messages by default."""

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
    meta: StreamMeta,
    validator: validator[T],
    validate: bool | None = None,
  ) -> StreamManager[T, Any, Any]:
    """Subscribe to one channel (see `StreamClient.subscribe`)."""
    if meta.get('default_account'):
      params = self.credentials.with_account(params)
    route = meta.get('route', {})
    whole = meta.get('envelope') == 'frame'
    should_validate = self.validate if validate is None else validate

    def deliver(frame: Frame) -> T:
      """Unwrap one push, then validate it unless validation is off."""
      message = payload(frame, whole=whole)
      if should_validate:
        return validator.python(message)
      else:
        return message

    key = stream_key(channel, [params[name] for name in route])
    return self.socket.subscribe(
      key,
      Subscription(key, channel, tuple(params.items())),
      request_channel=channel,
      message_key=message_key(channel, list(route.values())),
    ).map(deliver)
