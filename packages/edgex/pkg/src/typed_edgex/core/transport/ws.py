"""WebSocket transport: one connection for every public channel, one for the account stream.

Public channels are subscribed with `{"type": "subscribe", "channel": ...}`. Replies carry
no id, so requests go one at a time: an accepted one is matched by its channel, an error by
the request it echoes. The account stream takes no frames: it authenticates on the
handshake, sends a full snapshot, then updates. On both, the server sends `{"type": "ping", "time": ...}` every ten seconds and
expects a `pong` echoing `time`.

A dropped connection ends its streams with `NetworkError`; nothing is resubscribed.
"""

from typing_extensions import Any, AsyncIterable, Literal, Self, TypeVar, TypedDict
from dataclasses import dataclass, field, replace
from urllib.parse import urlencode
import asyncio
import json

from typed_core.util import Stream, StreamManager
from typed_core.validation import validator
from typed_core.ws import SerialReplies, Streams
from typed_core.ws.socket import Context
from typed_core.ws.streams import Subscription
import websockets

from ..auth import Credentials
from ..endpoint.stream import StreamClient, StreamMeta
from ..envelope import decode, error
from ..exc import AuthError, Error, NetworkError, RateLimited
from ..types import timestamp_millis

T = TypeVar('T')

PUBLIC_PATH = '/api/v1/public/ws'
PRIVATE_PATH = '/api/v1/private/ws'
ACCOUNT_CHANNEL = 'account'
"""Local name of the account stream, which has no channel on the wire."""
MAX_FRAME = 16 * 2**20
"""Largest frame accepted, in bytes: the `metadata` snapshot alone is over 400 KB."""
REPLY_TIMEOUT = 10
"""Seconds to wait for the reply to a subscribe or unsubscribe."""


class SubscribeReply(TypedDict):
  """The server's acknowledgement of a subscribe or unsubscribe."""

  type: Literal['subscribed', 'unsubscribed']
  channel: str


class ErrorContent(TypedDict):
  """Why the server rejected a frame."""

  code: str
  msg: str


class ErrorReply(TypedDict):
  """The server's rejection of a subscribe or unsubscribe."""

  type: Literal['error']
  content: ErrorContent


@dataclass
class EdgeXSocket(Streams[Any, None, None, None]):
  """A connection that answers edgeX's application-level pings."""

  pongs: set[asyncio.Task[None]] = field(default_factory=set, init=False, repr=False)
  """Pongs still being sent, kept referenced until they finish."""

  def pong(self, sent: str):
    """Answer a server ping, from the synchronous message handler."""
    if self.ctx_future.done():
      task = asyncio.create_task(send_pong(self.ctx_future.result(), sent))
      self.pongs.add(task)
      task.add_done_callback(self.pongs.discard)


async def send_pong(ctx: Context, sent: str):
  """Send one pong; a connection closing meanwhile is reported by its listener."""
  try:
    await ctx.ws.send(json.dumps({'type': 'pong', 'time': sent}))
  except websockets.exceptions.ConnectionClosed:
    pass


def echoed(request: Any) -> dict[str, Any] | None:
  """The channel request an error echoes as JSON text, `None` when it echoes anything else."""
  try:
    asked = json.loads(request)
  except (TypeError, ValueError):
    return None
  return asked if isinstance(asked, dict) and 'channel' in asked else None


@dataclass
class PublicSocket(SerialReplies[SubscribeReply | ErrorReply], EdgeXSocket):
  """The connection every public channel shares."""

  pending: object = field(default=None, init=False, repr=False)
  """The request whose reply is awaited."""

  async def send(self, msg: object):
    """Write one JSON frame."""
    ws = await self.ws
    await ws.send(json.dumps(msg))

  def parse_msg(self, msg: str | bytes) -> Subscription[Any] | None:
    """Route channel data to its subscription and replies to the waiting request."""
    frame = decode(msg)
    match frame.get('type'):
      case 'quote-event':
        return {'channel': frame['channel'], 'notification': frame['content']}
      case 'subscribed' | 'unsubscribed' | 'error':
        return self.route_reply(frame)
      case 'ping':
        self.pong(frame['time'])

  def route_reply(self, frame: Any) -> Subscription[Any] | None:
    """Hand a reply to the request it answers. An error that follows an accepted subscription
    goes to that subscription's stream, and one that answers nothing is dropped.
    """
    if frame['type'] == 'error':
      # edgeX echoes the request in its errors; its docs show that on accepted replies only.
      asked = echoed(frame['request']) if 'request' in frame else self.pending
    else:
      asked = {'type': frame['type'].removesuffix('d'), 'channel': frame['channel']}
    if asked is not None and asked == self.pending:
      self.pending = None
      self.replies.put_nowait(frame)
    elif frame['type'] == 'error' and isinstance(asked, dict):
      return {'channel': asked['channel'], 'notification': error(200, frame['content'])}

  async def request(self, msg: object) -> SubscribeReply | ErrorReply:
    """Send one frame and return its reply. No reply in time closes the connection, since a
    late one would answer the next request.
    """
    async with self.lock:
      ctx = await self.ctx
      self.pending = msg
      await self.send(msg)
      try:
        return await asyncio.wait_for(self.replies.get(), REPLY_TIMEOUT)
      except asyncio.TimeoutError:
        # Closing ends this request with the connection's own `NetworkError`.
        await self.close(ctx)
        raise

  def start(
    self, type: Literal['subscribe', 'unsubscribe'], channel: str
  ) -> asyncio.Task[SubscribeReply | ErrorReply]:
    """Start a request that outlives its caller, so that its reply is always consumed."""
    frame = {'type': type, 'channel': channel}
    task = asyncio.create_task(self.wait(self.request(frame)))
    task.add_done_callback(lambda done: done.cancelled() or done.exception())
    return task

  async def exchange(self, type: Literal['subscribe', 'unsubscribe'], channel: str):
    """Send one frame and check its reply.

    Raises:
      BadRequest: The server rejected it, for an unknown channel say.
    """
    reply = await asyncio.shield(self.start(type, channel))
    if reply['type'] == 'error':
      raise error(200, reply['content'])

  async def request_subscription(self, channel: str, params: None = None):
    """Subscribe to `channel`, taking it back if the caller gives up."""
    try:
      await self.exchange('subscribe', channel)
    except asyncio.CancelledError:
      self.start('unsubscribe', channel)
      raise

  async def request_unsubscription(self, channel: str, params: None = None):
    """Unsubscribe from `channel`."""
    await self.exchange('unsubscribe', channel)


@dataclass
class AccountSocket(EdgeXSocket):
  """The account stream's own connection, authenticated on every connect."""

  credentials: Credentials = field(kw_only=True)

  async def force_open(self) -> Context:
    """Sign the handshake, then connect.

    Raises:
      AuthError: edgeX rejected the credentials.
      RateLimited: Too many connections.
    """
    now = timestamp_millis.now()
    query = urlencode({'accountId': self.credentials.account_id, 'timestamp': now})
    self.url = f'{self.url.partition("?")[0]}?{query}'
    self.headers = self.credentials.headers(
      method='GET', path=PRIVATE_PATH, body=query, timestamp=now
    )
    try:
      return await super().force_open()
    except NetworkError as e:
      raise handshake_error(e) from e.__cause__

  def parse_msg(self, msg: str | bytes) -> Subscription[Any] | None:
    """Route account events to the one subscription.

    Raises:
      ApiError: The server sent an error frame; the stream ends with it.
    """
    frame = decode(msg)
    match frame.get('type'):
      case 'trade-event':
        return {'channel': ACCOUNT_CHANNEL, 'notification': frame['content']}
      case 'error':
        raise error(200, frame['content'])
      case 'ping':
        self.pong(frame['time'])

  async def request_subscription(self, channel: str, params: None = None):
    """Do nothing: connecting is what subscribes."""

  async def request_unsubscription(self, channel: str, params: None = None):
    """Do nothing: `SocketStreamClient` closes the connection."""


def handshake_error(error: NetworkError) -> Exception:
  """The exception a failed handshake stands for, by its HTTP status."""
  cause = error.__cause__
  status = (
    cause.response.status_code
    if isinstance(cause, websockets.exceptions.InvalidStatus)
    else None
  )
  if status in (400, 401, 403):
    return AuthError(status, 'Account stream rejected: check the credentials')
  elif status == 429:
    return RateLimited(status, 'Too many connections')
  else:
    return error


@dataclass(kw_only=True)
class SocketStreamClient(StreamClient):
  """Stream client over both connections. Each opens on first use."""

  public: PublicSocket
  account: AccountSocket | None
  """`None` for a client without credentials."""
  validate: bool = True
  """Validate pushed messages by default."""

  @classmethod
  def new(
    cls, base_url: str, *, credentials: Credentials | None, validate: bool
  ) -> Self:
    """Build both connections, without connecting."""
    return cls(
      public=PublicSocket(base_url + PUBLIC_PATH, max_size=MAX_FRAME),
      account=AccountSocket(
        base_url + PRIVATE_PATH, max_size=MAX_FRAME, credentials=credentials
      )
      if credentials is not None
      else None,
      validate=validate,
    )

  async def close(self):
    """Close both connections, ending every stream."""
    try:
      await self.public.__aexit__(None, None, None)
    finally:
      if self.account is not None:
        await self.account.__aexit__(None, None, None)

  def subscribe(
    self,
    channel: str,
    *,
    meta: StreamMeta,
    validator: validator[T] | None = None,
    validate: bool | None = None,
  ) -> StreamManager[T, None, None]:
    """Subscribe to `channel` on the socket `meta` picks.

    Raises:
      AuthError: The account stream, on a client built with `public=True`.
    """
    private = meta.get('socket') == 'private'
    check = self.validate if validate is None else validate

    def receive(message: Any) -> T:
      """Validate a push, or raise the error that ended the subscription."""
      if isinstance(message, Error):
        raise message
      return validator(message) if check and validator is not None else message

    manager = (
      StreamManager(self.subscribe_account)
      if private
      else self.public.subscribe(channel)
    )
    return manager.map(receive)

  async def subscribe_account(
    self,
  ) -> Stream[Any, None, None]:
    """Open the account stream; unsubscribing closes its connection, so that the next
    subscription starts with a fresh snapshot.
    """
    if (socket := self.account) is None:
      raise AuthError(
        'The account stream is private: build the client with credentials, not `public=True`.'
      )
    ctx = await socket.ctx
    try:
      stream = await socket.subscribe(ACCOUNT_CHANNEL)
    except asyncio.CancelledError:
      await socket.close(ctx)
      raise
    ended = False

    async def events() -> AsyncIterable[Any]:
      """The stream's events; closing the connection on purpose ends them quietly."""
      try:
        async for event in stream:
          yield event
      except NetworkError:
        if not ended:
          raise

    async def unsubscribe():
      """End the stream and close its connection, never a newer one."""
      nonlocal ended
      ended = True
      try:
        await stream.unsubscribe()
      finally:
        await socket.close(ctx)

    return replace(stream, stream=events(), unsubscribe=unsubscribe)
