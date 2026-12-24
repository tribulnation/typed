"""WebSocket of the Hyperliquid-compatible API, `wss://api.gains.trade/hl/{chain}/ws`: one
connection carrying subscriptions, info queries and exchange actions.

- `{"method": "post", "id", "request"}` is answered by `{"channel": "post", "data": {"id",
  "response"}}`, matched by `id`.
- `{"method": "subscribe" | "unsubscribe", "subscription"}` is acknowledged by
  `{"channel": "subscriptionResponse", "data": {"method", "subscription"}}`, or refused by
  `{"channel": "error", "data": message}`, which names no request: one is sent at a time.
- Messages are `{"channel", "data"}`. A market's channel is shared by all its
  subscriptions, so messages are routed by the market they name.
"""

from typing_extensions import Any, Literal, Mapping, TypedDict
from dataclasses import dataclass, field
from datetime import timedelta
import asyncio
import json
import logging

import websockets

from typed_core.ws.streams_rpc import Message, StreamsRpc

from ...exc import ApiError, NetworkError
from .trading import consume

logger = logging.getLogger(__name__)


class PostRequest(TypedDict):
  """An info query or a signed action, as sent over the WebSocket."""

  type: Literal['info', 'action']
  payload: Mapping[str, Any]


class PostResponse(TypedDict):
  """The answer to a `PostRequest`."""

  type: Literal['info', 'action', 'error']
  payload: Any


USER_CHANNELS = frozenset(
  {'userFills', 'userFundings', 'clearinghouseState', 'openOrders'}
)
"""The user channels whose messages name their user."""


def subscription_key(channel: str, parameters: Mapping[str, Any]) -> str:
  """The local identity of a subscription: `l2Book:BTC`, `candle:BTC:1m`, `allMids`.

  The messages of `orderUpdates`, `user` and `notification` name no user, so a connection
  can follow only one on those."""
  if channel in USER_CHANNELS:
    return f'{channel}:{parameters["user"].lower()}'
  scope = (parameters[name] for name in ('coin', 'interval') if name in parameters)
  return ':'.join((channel, *scope))


def message_key(channel: str, data: Any) -> str:
  """The `subscription_key` of the subscription a message belongs to."""
  match channel:
    case 'l2Book' | 'bbo' | 'activeAssetCtx':
      return f'{channel}:{data["coin"]}'
    case 'trades':
      return f'{channel}:{data[0]["coin"]}' if data else channel
    case 'candle':
      return f'{channel}:{data["s"]}:{data["i"]}'
    case _ if channel in USER_CHANNELS:
      return f'{channel}:{data["user"].lower()}'
    case _:
      return channel


def answers(frame: Mapping[str, Any], *, sent: Mapping[str, Any]) -> bool:
  """Whether `frame` answers the subscribe or unsubscribe `sent`: an acknowledgement echoes
  it, and an error names nothing (one that comes after its request timed out is taken for the
  next one's)."""
  if frame['channel'] == 'error':
    return True
  else:
    data = frame['data']
    return (
      data['method'] == sent['method']
      and sent['subscription'].items() <= data['subscription'].items()
    )


@dataclass
class HyperliquidSocket(
  StreamsRpc[PostRequest, PostResponse, Any, Mapping[str, Any], Any, Any]
):
  """One connection to the Hyperliquid-compatible WebSocket."""

  ping_interval: timedelta = field(kw_only=True, default=timedelta(seconds=30))
  max_size: int | None = field(kw_only=True, default=16 * 2**20)
  """Largest frame accepted, in bytes: two weeks of one-minute candles exceed 1 MiB."""
  reply_timeout: timedelta = field(kw_only=True, default=timedelta(seconds=10))
  """How long a request waits for its reply before raising `NetworkError`."""
  subscription_lock: asyncio.Lock = field(
    default_factory=asyncio.Lock, init=False, repr=False
  )
  """Held by the subscribe or unsubscribe awaiting its reply."""
  awaited: 'tuple[Mapping[str, Any], asyncio.Future[Mapping[str, Any]]] | None' = field(
    default=None, init=False, repr=False
  )
  """The subscribe or unsubscribe sent, and the reply it is waiting for."""

  async def send(self, frame: Mapping[str, Any]):
    """Send one frame.

    Raises:
      NetworkError: The connection is gone.
    """
    ws = await self.ws
    try:
      await ws.send(json.dumps(frame))
    except websockets.exceptions.WebSocketException as error:
      raise NetworkError('Error sending a request') from error

  async def ping(self, ws: websockets.ClientConnection):
    """Keep the connection from being closed as idle."""
    await ws.send('{"method":"ping"}')

  async def rpc_send(self, id: int, req: PostRequest):
    """Send an identified info query or action."""
    await self.send({'method': 'post', 'id': id, 'request': req})

  async def post(self, request: PostRequest) -> Any:
    """Send an info query or a signed action and return the payload answering it.

    Raises:
      ApiError: The venue refused it.
      NetworkError: The connection dropped, or no reply arrived within `reply_timeout`; an
        action may have been executed.
    """
    await self.ctx  # connecting has its own timeout
    try:
      reply = await asyncio.wait_for(
        self.rpc_request(request), self.reply_timeout.total_seconds()
      )
    except asyncio.TimeoutError:
      raise NetworkError(
        f'No reply within {self.reply_timeout.total_seconds():g} s'
      ) from None
    if reply['type'] == 'error':
      raise ApiError(reply['payload'])
    elif reply['type'] == 'info':
      return reply['payload']['data']
    else:
      return reply['payload']

  async def request_subscription(
    self, channel: str, params: Mapping[str, Any] | None = None
  ) -> Any:
    """Subscribe. A subscription the connection still holds, because an earlier attempt was
    acknowledged after its timeout, is made anew, so that its first message comes again."""
    reply = await self.change_subscription('subscribe', channel, params or {})
    if reply['channel'] == 'error' and str(reply['data']).startswith(
      'Already subscribed'
    ):
      await self.request_unsubscription(channel, params)
      reply = await self.change_subscription('subscribe', channel, params or {})
    if reply['channel'] == 'error':
      raise ApiError(reply['data'])
    return reply['data']

  async def request_unsubscription(
    self, channel: str, params: Mapping[str, Any] | None = None
  ) -> Any:
    """Unsubscribe."""
    reply = await self.change_subscription('unsubscribe', channel, params or {})
    if reply['channel'] == 'error':
      raise ApiError(reply['data'])
    return reply['data']

  async def change_subscription(
    self,
    method: Literal['subscribe', 'unsubscribe'],
    channel: str,
    params: Mapping[str, Any],
  ) -> Mapping[str, Any]:
    """Send a subscribe or unsubscribe and return the frame answering it.

    A cancelled caller leaves it waiting for its reply, so that the reply cannot answer the
    next request; the subscription it made is then dropped.

    Raises:
      NetworkError: The connection dropped, or no reply arrived within `reply_timeout`.
    """
    frame = {'method': method, 'subscription': {'type': channel, **params}}
    left = asyncio.Event()

    async def change() -> Mapping[str, Any]:
      """Make the change, one at a time, whether or not its caller is still there."""
      async with self.subscription_lock:
        if left.is_set() and method == 'subscribe':
          raise asyncio.CancelledError
        reply = await self.request_reply(frame)
        if left.is_set() and method == 'subscribe' and reply['channel'] != 'error':
          await self.request_reply({**frame, 'method': 'unsubscribe'})
        return reply

    task = asyncio.ensure_future(change())
    try:
      return await asyncio.shield(task)
    except asyncio.CancelledError:
      left.set()
      task.add_done_callback(consume)
      raise

  async def request_reply(self, frame: Mapping[str, Any]) -> Mapping[str, Any]:
    """Send a subscribe or unsubscribe frame and wait for its reply. The caller holds
    `subscription_lock`."""
    ctx = await self.ctx
    reply: asyncio.Future[Mapping[str, Any]] = (
      asyncio.get_running_loop().create_future()
    )
    self.awaited = (frame, reply)
    try:
      await self.send(frame)
      return await asyncio.wait_for(
        self.wait(reply, ctx=ctx), self.reply_timeout.total_seconds()
      )
    except asyncio.TimeoutError:
      raise NetworkError(
        f'No reply to {frame} within {self.reply_timeout.total_seconds():g} s'
      ) from None
    finally:
      self.awaited = None

  def on_reply(self, frame: Mapping[str, Any]):
    """Hand a reply to the subscribe or unsubscribe it answers, or drop it."""
    if self.awaited is not None:
      sent, reply = self.awaited
      if not reply.done() and answers(frame, sent=sent):
        reply.set_result(frame)
        return
    logger.warning('Dropping a reply no request is waiting for: %.200s', frame)

  def parse_msg(self, msg: str | bytes) -> Message[PostResponse, Any] | None:
    """Route a frame to the request it answers or to its subscription."""
    try:
      return self.route(json.loads(msg))
    except (ValueError, KeyError, TypeError, AttributeError):
      logger.warning('Dropping an unexpected frame: %.200r', msg, exc_info=True)

  def route(self, frame: Any) -> Message[PostResponse, Any] | None:
    """`parse_msg`, for a decoded frame."""
    match frame['channel']:
      case 'pong':
        pass
      case 'post':
        data = frame['data']
        return {'kind': 'response', 'id': data['id'], 'response': data['response']}
      case 'subscriptionResponse' | 'error':
        self.on_reply(frame)
      case channel:
        data = frame['data']
        return {
          'kind': 'subscription',
          'channel': message_key(channel, data),
          'notification': data,
        }
