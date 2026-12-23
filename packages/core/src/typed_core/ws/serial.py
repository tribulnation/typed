from typing_extensions import Any, TypeVar, Generic
from abc import abstractmethod
from dataclasses import dataclass, field
import asyncio

from typed_core.exceptions import NetworkError
from .socket import Context, Socket

Reply = TypeVar('Reply', default=Any)

@dataclass
class SerialReplies(Socket, Generic[Reply]):
  """Mixin for a `Socket` whose replies carry no correlation id.

  Sends one request at a time and matches replies to requests by arrival order alone — the
  only correlation a venue like this gives you.

  ### Features
  - `request` to send one message and await its reply, serialized against every other
    concurrent `request()` call on the same connection

  ### Requires implementing
  - `send` to write one message to the wire

  Route a parsed reply into `self.replies.put_nowait(...)` from `parse_msg` (`Streams`) or
  `on_msg` (`Socket`), and return `None`/skip it there; this class never parses incoming
  messages itself, it only fulfills replies routed to it.

  List it before `Streams` or `Socket` in the bases. It cannot be combined with `Rpc` or
  `StreamsRpc`, whose own `replies` it would clash with. The combining subclass needs its
  own `@dataclass` (same as `Streams` itself does over `Socket`) for the merged fields to
  resolve into one `__init__`.

  ### Concurrency Contract
  1. Requests: many concurrent `request()` calls OK, serialized internally
  """
  replies: asyncio.Queue[Reply] = field(default_factory=asyncio.Queue, init=False, repr=False)
  lock: asyncio.Lock = field(default_factory=asyncio.Lock, init=False, repr=False)
  unanswered: int = field(default=0, init=False, repr=False)
  """Requests on this connection whose reply has not arrived, cancelled ones included."""

  @abstractmethod
  async def send(self, msg: object):
    ...

  def connection_closed(self, ctx: Context):
    """Forget the replies of a closed connection, so none answers a later request."""
    while not self.replies.empty():
      self.replies.get_nowait()
    self.unanswered = 0
    super().connection_closed(ctx)

  async def request(self, msg: object) -> Reply:
    """Send `msg` and return its reply, serialized against concurrent callers.

    The reply to a request that was cancelled still arrives: it is discarded. If it never
    arrives, the next request times out in its place.

    Args:
      msg: Message to send.

    Raises:
      NetworkError: The connection dropped, or no reply came within `timeout`. The latter
        closes the connection, since a late reply would answer the next request.
    """
    async def exchange() -> Reply:
      """Send, then skip the replies to cancelled requests."""
      ctx = await self.ctx
      # Counted first: a request cancelled while sending may be on the wire already.
      self.unanswered += 1
      try:
        await self.send(msg)
      except Exception:
        if ctx.alive:
          self.unanswered -= 1
        raise
      while True:
        reply = await self.replies.get()
        self.unanswered -= 1
        if self.unanswered == 0:
          return reply

    async def timed() -> Reply:
      """Limit `exchange`. Inside `wait`, since before Python 3.12 `wait_for` can swallow a
      cancellation."""
      return await asyncio.wait_for(exchange(), self.timeout.total_seconds())

    async with self.lock:
      ctx = await self.ctx
      try:
        return await self.wait(timed(), ctx=ctx)
      except asyncio.TimeoutError as e:
        # A server that does not reply may not answer the close handshake either.
        ctx.ws.transport.abort()
        await self.close(ctx)
        raise NetworkError('No reply arrived in time') from e
