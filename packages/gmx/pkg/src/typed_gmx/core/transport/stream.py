"""WebSocket transport of the public stream.

One connection carries every channel. Each request is answered with an `ack` listing all
the channels the connection holds, after an `error` when something was wrong with it; the
channel being in that list is what tells whether a subscription worked. Neither message has
an id, but acks come in the order of the requests.

GMX closes every connection after 12 to 18 minutes. The open streams then raise
`NetworkError`; subscribing again opens a new connection.
"""

from typing_extensions import Any, Sequence, TypedDict
from collections import deque
from dataclasses import dataclass, field
import asyncio
import json

from typed_core.util import StreamManager
from typed_core.ws import Streams
from typed_core.ws.socket import Context
from typed_core.ws.streams import Subscription

from ..endpoint.stream import StreamClient
from ..exc import ApiError, BadRequest, LogicError, NetworkError, RateLimited

SNAPSHOTS = ('prices', 'book')
"""Channels whose every frame is the whole state."""
LIMIT_REACHED = 'subscription limit reached'
BURST = 15
BURST_PERIOD = 10
"""At most `BURST` requests per `BURST_PERIOD` seconds: GMX drops a connection that sends
more than about 20 at once and then 2 a second."""


class Reply(TypedDict):
  """The answer to one request."""

  channels: Sequence[str]
  """Every channel the connection now holds."""
  problem: str | None
  """The `error` that came before the `ack`."""


@dataclass
class StreamSocket(Streams[Any, None, Reply, Reply]):
  """The connection."""

  waiting: deque[asyncio.Future[Reply]] = field(
    default_factory=deque, init=False, repr=False
  )
  """One entry per request sent and not answered yet, oldest first. A request that gave up
  stays, so that its late `ack` is not taken for the next one's."""
  problem: str | None = field(default=None, init=False, repr=False)
  """The `error` received since the last `ack`."""
  sent: deque[float] = field(
    default_factory=lambda: deque(maxlen=BURST), init=False, repr=False
  )
  """When the last requests on this connection were sent."""
  sending: asyncio.Lock = field(default_factory=asyncio.Lock, init=False, repr=False)

  def parse_msg(self, msg: str | bytes) -> Subscription[Any] | None:
    """Route a channel's frame to its subscription, and an `ack` to its request."""
    frame = json.loads(msg)
    if 'ch' in frame:
      return {'channel': frame['ch'], 'notification': frame}
    elif frame.get('op') == 'error':
      self.problem = frame['message']
    elif frame.get('op') == 'ack' and self.waiting:
      request, problem = self.waiting.popleft(), self.problem
      self.problem = None
      if not request.done():
        request.set_result({'channels': frame['channels'], 'problem': problem})

  def connection_closed(self, ctx: Context):
    """Forget the closed connection's requests: whoever waits on one gets the drop."""
    self.waiting.clear()
    self.sent.clear()
    self.problem = None
    super().connection_closed(ctx)

  async def ask(self, op: str, channel: str) -> Reply:
    """Send one request and wait for its answer.

    Raises:
      NetworkError: No answer came in time.
    """
    ws = await self.ws
    answer = asyncio.get_running_loop().create_future()
    async with self.sending:
      if len(self.sent) == BURST:
        await asyncio.sleep(self.sent[0] + BURST_PERIOD - answer.get_loop().time())
      self.sent.append(answer.get_loop().time())
      self.waiting.append(answer)
      await ws.send(json.dumps({'op': op, 'channels': [channel]}))
    try:
      return await asyncio.wait_for(answer, self.timeout.total_seconds())
    except asyncio.TimeoutError:
      raise NetworkError(f'No answer to {op} {channel}', sent=True) from None

  async def request_subscription(self, channel: str, params: None = None) -> Reply:
    """Subscribe to a channel.

    Raises:
      BadRequest: GMX does not serve the channel.
      RateLimited: The connection already holds as many channels as GMX allows.
      NetworkError: No answer came in time.
    """
    reply = await self.ask('subscribe', channel)
    problem = reply['problem']
    if channel in reply['channels']:
      return reply
    elif problem == LIMIT_REACHED:
      raise RateLimited(f'{channel}: {problem}', reply)
    elif problem is not None:
      raise BadRequest(f'{channel}: {problem}', reply)
    else:
      raise ApiError(f'{channel}: the stream did not add it', reply)

  async def request_unsubscription(self, channel: str, params: None = None) -> Reply:
    """Unsubscribe from a channel."""
    return await self.ask('unsubscribe', channel)


@dataclass(kw_only=True)
class SocketStreamClient(StreamClient):
  """The stream's channels, over one connection."""

  socket: StreamSocket | None
  """`None` on a chain without a stream."""
  validate: bool

  async def __aenter__(self):
    if self.socket is not None:
      await self.socket.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    if self.socket is not None:
      await self.socket.__aexit__(exc_type, exc_value, traceback)

  def subscribe(self, channel: str) -> StreamManager[Any, Any, Any]:
    """Subscribe to a channel. Each frame of `prices` and `book:` replaces the one before,
    so a slow reader of those gets only the newest; other channels deliver every frame.

    Raises:
      LogicError: GMX serves no stream on this chain.
    """
    if self.socket is None:
      raise LogicError('GMX streams only on Arbitrum and its testnet')
    return self.socket.subscribe(
      channel, keep_latest=channel.partition(':')[0] in SNAPSHOTS
    )
