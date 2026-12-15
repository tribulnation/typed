"""dYdX Indexer WebSocket transport (design §2/§5/§6/§8, 2026-08-31 codegen mechanization).

`IndexerWsClient` is the shared transport every Indexer WebSocket leaf's resolved core
(`StreamsMixin`) forwards through. Every stream's push envelope is the identical
`{type, channel, ..., contents: X}` shape (`envelope.payload` is uniformly `'contents'`
across all 7 streams) -- a fixed core convention, not a per-call `meta` fact, so `streams`
declares no `[cores.streams].meta` schema at all.
"""

from typing_extensions import AsyncIterable, Literal, Any, NotRequired, Self, TypedDict, TypeVar, cast
from types import UnionType
from dataclasses import dataclass, field
import asyncio
import json
import logging
import re

import orjson
import pydantic

from typed_core import LogicError, BadRequest, NetworkError
from typed_core.util import Stream, StreamManager
from typed_core.validation import validator
from typed_core.ws.socket import Context
from typed_core.ws.streams import Streams, Subscription

logger = logging.getLogger('dydx.indexer.streams')

INDEXER_WS_URL = 'wss://indexer.dydx.trade/v4/ws'
INDEXER_TESTNET_WS_URL = 'wss://indexer.v4testnet.dydx.exchange/v4/ws'

CHANNEL_PLACEHOLDER = re.compile(r'\{([^{}]+)\}')
"""A `{placeholder}` name in a channel template -- the same shape `docs/spec/
authoring.md` rule 8's own channel templates use everywhere else."""

T = TypeVar('T')
R = TypeVar('R', default=Any)
"""A stream's subscribe-reply type -- `Any` for a call that passes no `reply_type`, so a
channel whose spec declares no `reply` keeps the untyped slot it always had."""


class BaseMessage(TypedDict):
  """BaseMessage payload."""
  connection_id: str
  message_id: int


class Connected(BaseMessage):
  """Connected payload."""
  type: Literal['connected']


class Channel(TypedDict):
  """Channel payload."""
  channel: str
  id: NotRequired[str]


class Subscribed(BaseMessage, Channel):
  """Subscribed payload."""
  type: Literal['subscribed']
  contents: Any


class Unsubscribed(BaseMessage, Channel):
  """Unsubscribed payload."""
  type: Literal['unsubscribed']


class Error(BaseMessage):
  """Error payload. dYdX names no channel in it, so it answers the request in flight."""
  type: Literal['error']
  message: NotRequired[str]
  """dYdX's reason, e.g. a channel already subscribed on this connection."""


class Notification(BaseMessage, Channel):
  """Stream notification payload."""
  type: Literal['channel_data', 'channel_batch_data']
  version: str
  contents: Any


Msg = Connected | Subscribed | Unsubscribed | Error | Notification
MsgT: type[Msg] = Msg  # pyright: ignore[reportAssignmentType]

msg_adapter = pydantic.TypeAdapter(MsgT)


class Request(Channel):
  """Subscribe or unsubscribe request."""
  type: Literal['subscribe', 'unsubscribe']
  batched: NotRequired[bool]


class ReplyMismatch(NetworkError):
  """A reply is not the request in flight's (another channel, or another kind): the
  connection's request/reply pairing is lost, so the connection is closed and its channels
  resubscribe on a fresh one."""


class Params(TypedDict, total=False):
  """Params payload."""
  batched: bool


def parse_channel_id(channel_id: str) -> tuple[str, str | None]:
  """Split a stream channel id into channel and subscription id.

  Args:
    channel_id: Stream channel id.

  Returns:
    The parsed value.
  """
  if ':' in channel_id:
    channel, id = channel_id.split(':')
    return channel, id
  else:
    return channel_id, None


def channel_id(msg: Channel) -> str:
  """Build the local stream channel key for an indexer message or request.

  Args:
    msg: WebSocket message.

  Returns:
    The parsed value.
  """
  out = msg['channel']
  if (id := msg.get('id')) is not None and id != msg['channel']:  # yes that happens, it's a dydx bug
    out += f':{id}'
  return out


REPLY_TYPES: dict[str, str] = {'subscribe': 'subscribed', 'unsubscribe': 'unsubscribed'}
"""The reply type each request type is answered with, besides `error`."""


def answers(reply: 'Error | Subscribed | Unsubscribed', msg: Request) -> bool:
  """Whether `reply` can be `msg`'s: an `error` (dYdX names no channel in it), or a reply of
  `msg`'s kind naming its channel.

  Args:
    reply: A `subscribed`, `unsubscribed` or `error` reply.
    msg: The request it is paired with.
  """
  if reply['type'] == 'error':
    return True
  return reply['type'] == REPLY_TYPES[msg['type']] and channel_id(reply) == channel_id(msg)


@dataclass
class IndexerWsClient(Streams[Notification, Params, Subscribed, Unsubscribed]):
  """Typed-core WebSocket transport for dYdX indexer streams."""
  url: str = INDEXER_WS_URL
  validate: bool = True
  lock: asyncio.Lock = field(default_factory=asyncio.Lock, init=False, repr=False)
  """Serializes requests: replies are paired with the one request in flight."""
  replies: asyncio.Queue[Error | Subscribed | Unsubscribed] = field(default_factory=asyncio.Queue)
  """Replies of the current connection, not yet taken by a request."""
  abandoned: list[tuple[Context, Request]] = field(default_factory=list, init=False, repr=False)
  """Requests sent whose caller was cancelled before their reply came, in sending order.
  Their replies are still due, ahead of any later request's, and are taken by the next one."""
  abandoned_timeout: float = 10.0
  """Seconds to wait for an abandoned request's reply before giving the connection up."""
  closing: 'asyncio.Future[None] | None' = field(default=None, init=False, repr=False)
  """The close `abandoned_timed_out` started, kept so it is not collected mid-way."""

  def connection_closed(self, ctx: Context):
    """Drop the closed connection's leftover replies: their requests are gone, and a new
    connection's first request must never take one of them."""
    self.replies = asyncio.Queue()
    self.abandoned = [(c, m) for c, m in self.abandoned if c is not ctx and c.alive]
    super().connection_closed(ctx)

  def parse_msg(self, msg: str | bytes) -> Subscription | None:
    """Parse an indexer WebSocket message.

    Args:
      msg: WebSocket message.

    Returns:
      The parsed value.
    """
    obj = msg_adapter.validate_json(msg)
    match obj['type']:
      case 'subscribed' | 'unsubscribed' | 'error':
        self.replies.put_nowait(obj)
      case 'channel_data' | 'channel_batch_data':
        channel = channel_id(obj)
        return {'channel': channel, 'notification': obj}

  async def send(self, msg: object, *, ctx: Context | None = None):
    """Send a WebSocket message to the indexer.

    Args:
      msg: WebSocket message.
      ctx: Connection to send on; defaults to the current one.
    """
    ws = (ctx or await self.ctx).ws
    await ws.send(orjson.dumps(msg), text=True)

  async def request(self, msg: Request) -> Error | Subscribed | Unsubscribed:
    """Send a request and wait for its reply.

    Replies come in request order, so a request first takes the replies still due to
    abandoned ones (`settle_abandoned`). Its own reply must then be of its kind
    (`subscribed` for a subscribe, `unsubscribed` for an unsubscribe, or `error`) and
    name its channel. Any other reply means the pairing is lost: the connection is
    closed, so all its channels resubscribe cleanly, and the request fails with a
    `NetworkError`.

    A caller cancelled while its request waits for the reply leaves the request
    abandoned, never its reply to the next request.

    Args:
      msg: Subscribe or unsubscribe request.

    Returns:
      The subscription, unsubscription, or error reply.

    Raises:
      NetworkError: The reply is not `msg`'s, and the connection was closed.
    """
    async with self.lock:
      ctx = await self.ctx
      await self.settle_abandoned(ctx)
      try:
        await self.send(msg, ctx=ctx)
        reply = await self.replies.get()
      except asyncio.CancelledError:
        if ctx.alive:
          self.abandoned.append((ctx, msg))
        raise
      if not answers(reply, msg):
        await self.mismatch(ctx, reply, msg)
      return reply

  async def settle_abandoned(self, ctx: Context):
    """Take the replies due to `ctx`'s abandoned requests, oldest first.

    An abandoned unsubscribe's reply, or an error, is dropped: nothing is left
    subscribed. An abandoned subscribe that succeeded left the server pushing a channel
    nobody reads, which it would also refuse to subscribe again: it is unsubscribed
    here, and that reply settled in turn. A reply that is not the abandoned request's,
    or one that never comes (`abandoned_timeout`), closes the connection.

    Every wait is a plain `Queue.get`, which never takes a reply when its caller is
    cancelled; the timeout closes the connection from a timer instead.

    Args:
      ctx: The connection the next request goes out on.

    Raises:
      NetworkError: The connection was closed.
    """
    while self.abandoned:
      owner, msg = self.abandoned[0]
      if owner is not ctx:
        self.abandoned.pop(0)
        continue
      timer = asyncio.get_running_loop().call_later(
        self.abandoned_timeout, self.abandoned_timed_out, ctx, msg
      )
      try:
        reply = await self.replies.get()
      finally:
        timer.cancel()
      self.abandoned.pop(0)
      if not answers(reply, msg):
        await self.mismatch(ctx, reply, msg)
      if reply['type'] == 'subscribed':
        undo: Request = {'type': 'unsubscribe', 'channel': msg['channel']}
        if 'id' in msg:
          undo['id'] = msg['id']
        logger.warning(
          'dYdX indexer subscribed %s for an abandoned request; unsubscribing', channel_id(msg)
        )
        # Recorded before sending: its reply is due whatever happens to this caller.
        self.abandoned.insert(0, (ctx, undo))
        await self.send(undo, ctx=ctx)

  def abandoned_timed_out(self, ctx: Context, msg: Request):
    """Close `ctx`, which never replied to the abandoned `msg`; its waiters fail."""
    if ctx.alive and not ctx.closed:
      logger.error(
        'dYdX indexer never replied to an abandoned %s of %s; closing the connection',
        msg['type'], channel_id(msg),
      )
      self.closing = asyncio.ensure_future(self.close(ctx))

  async def mismatch(self, ctx: Context, reply: 'Error | Subscribed | Unsubscribed', msg: Request):
    """Close `ctx`, whose replies no longer pair with its requests, and raise.

    Raises:
      NetworkError: Always: `ReplyMismatch`, or the closed connection's failure when
        closing it ends the wait first.
    """
    got = f'{reply["type"]} of {channel_id(reply)}' if reply['type'] != 'error' else 'error'
    sent = f'{msg["type"]} of {channel_id(msg)}'
    logger.error('dYdX indexer replied %s to a %s; closing the connection', got, sent)
    await self.close(ctx)
    raise ReplyMismatch(f'Reply {got} to a {sent}')

  async def request_subscription(self, channel: str, params: Params | None = None) -> Subscribed:
    """Request an indexer WebSocket subscription.

    Args:
      channel: Stream channel name.
      params: Query parameters.

    Returns:
      The parsed value.
    """
    channel, id = parse_channel_id(channel)
    msg: Request = {
      'type': 'subscribe',
      'channel': channel,
    }
    if (params or {}).get('batched', False):
      msg['batched'] = True
    if id is not None:
      msg['id'] = id
    reply = await self.request(msg)
    if reply['type'] == 'error':
      raise BadRequest(reply)
    elif reply['type'] != 'subscribed':
      raise LogicError(f'Unexpected response type: {reply}')
    return reply

  async def request_unsubscription(self, channel: str, params: Params | None = None) -> Unsubscribed:
    """Request an indexer WebSocket unsubscription.

    Args:
      channel: Stream channel name.
      params: Query parameters.

    Returns:
      The parsed value.
    """
    channel, id = parse_channel_id(channel)
    msg: Request = {
      'type': 'unsubscribe',
      'channel': channel,
    }
    if id is not None:
      msg['id'] = id
    reply = await self.request(msg)
    if reply['type'] == 'error':
      raise BadRequest(reply)
    if reply['type'] != 'unsubscribed':
      raise LogicError(f'Unexpected response type: {reply}')
    return reply


@dataclass(kw_only=True)
class StreamsMixin:
  """Base for every generated Indexer WebSocket endpoint module -- the resolved `core`
  for the `indexer/streams/` subtree (`codegen/config.toml`)."""

  client: IndexerWsClient = field(default_factory=IndexerWsClient)

  async def __aenter__(self) -> Self:
    """Enter the indexer client context."""
    await self.client.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    """Exit the indexer client context."""
    await self.client.__aexit__(exc_type, exc_value, traceback)

  def subscribe(
    self,
    channel: str,
    request: Any = None,
    *,
    meta: dict[str, Any] | None = None,
    validate: bool | None = None,
    request_type: type[Any] | UnionType | None = None,
    response_type: type[T] | UnionType | None = None,
    reply_type: type[R] | UnionType | None = None,
  ) -> StreamManager[T, R, Unsubscribed]:
    """Subscribe to one Indexer WebSocket channel (design §2/§8): substitute every
    `{placeholder}` `channel`'s own template declares against `request`'s matching
    field, in the order they're declared, then join the substituted pieces back
    together at the position they occupied in `id` -- the wire's own subscribe frame
    has exactly one `id` slot (`IndexerWsClient.request_subscription`/
    `parse_channel_id`), so a multi-field channel like `'v4_candles:{market}/
    {resolution}'` composes its own real fields into that one slot, never sends them
    separately. Also defaults `batched` to `True` when the caller omits it, and --
    once subscribed -- extracts each push's `contents` (batched or not), each
    validated through `response_type`'s validator, and the subscribe reply's own
    `contents`, validated through `reply_type`'s (ADR 0022) and handed back as
    `Stream.reply`. The two are separate types on purpose: `response_type` describes a
    pushed message, and the reply is a different shape on several channels
    (`v4_orderbook` acks with `{price, size}` objects and pushes `[price, size]` tuples).

    Generalized from a hardcoded single `{id}` placeholder (this method's own
    previous shape) once `raw_candles`/`raw_subaccounts`/`raw_parent_subaccounts`
    stopped needing a hand-written `market`/`resolution`-splitting wrapper on top --
    every `{placeholder}` still resolves the identical way `{id}` alone used to,
    just generalized to any field name `channel`'s own template names, matching
    design §7's "core, not codegen, resolves any `{placeholder}`" rule exactly.

    Args:
      channel: Wire channel template, e.g. `'v4_candles:{market}/{resolution}'` --
        `core`, not codegen, resolves any `{placeholder}` against `request`'s own
        fields (design §7/§8).
      request: The generated `Parameters` value (a `TypedDict` instance, or `None` for a
        parameterless subscription).
      meta: Unused -- `streams` declares no `meta` schema (every push's envelope is the
        same fixed shape); kept for signature parity with `IndexerMixin.request`.
      validate: Per-call override of reply and pushed-payload validation.
      request_type: The generated parameters type, used to serialize `request`.
      response_type: The generated payload type, used to validate each pushed message's
        extracted `contents`; never applied to the subscribe reply.
      reply_type: The generated reply type, used to validate the subscribe reply's
        extracted `contents`; never applied to a pushed message. Omitted for a channel
        whose spec declares no `reply`, whose reply is then handed back as-is.
    """
    values: dict[str, Any] = (
      json.loads(validator(cast(type, request_type)).dump(request))
      if request_type is not None and request is not None
      else {}
    )
    resolved_channel = channel
    for placeholder in CHANNEL_PLACEHOLDER.findall(channel):
      if placeholder in values:
        resolved_channel = resolved_channel.replace(
          f'{{{placeholder}}}', str(values.pop(placeholder)),
        )
    batched = values.pop('batched', True)
    if batched is None:
      batched = True
    params: Params = {'batched': batched}
    should_validate = self.client.validate if validate is None else validate

    async def impl() -> Stream[T, R, Unsubscribed]:
      """Open the subscription and build the parsed, unsubscribable stream."""
      subscription = await self.client.subscribe(resolved_channel, params)

      async def parsed_stream() -> AsyncIterable[Any]:
        """Yield each pushed message's own `contents`, one item at a time."""
        async for msg in subscription:
          data = msg['contents']
          items = data if batched else [data]
          for item in items:
            yield (
              validator(cast(type, response_type)).python(item)
              if should_validate and response_type is not None
              else item
            )

      # The `subscribed` reply's `contents` goes through `reply_type`, never
      # `response_type`: that type describes a *pushed* message, and on several channels
      # the reply is a different shape altogether -- `v4_orderbook` replies with the full
      # book as `{price, size}` objects while its pushes carry `[price, size]` tuples
      # (also `v4_block_height`, `v4_candles`, `v4_trades`), so validating the reply with
      # the push type raised `ValidationError` before the first message ever arrived (SDK
      # PoC report, 2026-09-06, live on testnet). Each channel's spec now declares its own
      # `reply` schema, generated as the `reply_type=` passed here (ADR 0022).
      try:
        reply_contents = subscription.reply['contents']
        reply: R = (
          validator(cast(type, reply_type)).python(reply_contents)
          if should_validate and reply_type is not None
          else reply_contents
        )
      except Exception:
        # No Stream has been returned to own cleanup if the acknowledgement fails.
        await subscription.unsubscribe()
        raise
      return Stream(reply, parsed_stream(), subscription.unsubscribe)

    return StreamManager(impl)

  @classmethod
  def new(cls, url: str = INDEXER_WS_URL, *, validate: bool = True) -> Self:
    """Create a mainnet indexer streams client.

    Args:
      url: Indexer WebSocket URL.
      validate: Default response validation setting.

    Returns:
      The configured indexer streams client.
    """
    return cls(client=IndexerWsClient(url=url, validate=validate))
