"""WebSocket transport: the request/reply-plus-channel-push socket of Kraken Spot v2 and of
the unified WebSocket for derivatives, which speaks the same protocol (`FuturesConnection`).

Kraken correlates every reply -- subscribe/unsubscribe acks and trading-method replies
alike -- by the same client-supplied `req_id`, so `typed_core.ws.StreamsRpc` is a
direct fit: `request_subscription`/`request_unsubscription` are just `rpc_request` calls
with `method: "subscribe"`/`"unsubscribe"`.

One `KrakenSocketClient` class backs the public and private connections of both -- the only
difference is whether it was built with a `token_cache`/`fetch_token` pair, mirroring how `transport/http.py`'s
`credentials` field alone distinguishes public/private HTTP calls on one client class.
When present, the token is merged into every outgoing `params` (subscribe requests and
RPC calls alike), since Kraken attaches it the same way in both cases.

Verified live: on one connection Kraken takes each pair of a channel once, whatever the
options. A second book depth or OHLC interval of a pair is refused as `Already
subscribed`, and book pushes do not say their depth. So a push is routed by its channel
and pair, and each set of options (depth, interval, ...) has its own connection.
"""

from typing_extensions import (
  Any,
  Awaitable,
  Callable,
  Literal,
  Mapping,
  NotRequired,
  Sequence,
  TypeVar,
  cast,
)
from collections import deque
from contextlib import suppress
from dataclasses import dataclass, field, replace
from datetime import timedelta
from decimal import Decimal
import asyncio
import json

from websockets.exceptions import WebSocketException

from typed_core.exceptions import NetworkError
from typed_core.util import StreamManager
from typed_core.validation import TypedDict, validator
from typed_core.ws import StreamsRpc
from typed_core.ws.socket import Context
from typed_core.ws.streams_rpc import Message, Response, Subscription

from ..auth import AuthResult, TokenCache
from ..endpoint.socket import SocketClient
from ..envelope import raise_error

T = TypeVar('T')

SPOT_WS_URL = 'wss://ws.kraken.com/v2'
SPOT_WS_AUTH_URL = 'wss://ws-auth.kraken.com/v2'
FUTURES_WS_URL = 'wss://uws.kraken.com/v2/public'
FUTURES_WS_AUTH_URL = 'wss://uws.kraken.com/v2/private'
FUTURES_REQUESTS_PER_SECOND = 20
"""How many requests a derivatives connection sends in a second. Kraken takes 25
(measured, not documented). Its refusal of more does not name the request, whose caller
would wait forever."""
ACCOUNT_CHANNELS = frozenset(('balances', 'ledgers', 'preferences'))
"""Channels of the unified WebSocket that cover every asset class at once."""


class Notification(TypedDict):
  """One channel push: a subscription snapshot/update, or the automatic `heartbeat`
  (which carries no `type`/`data`).
  """

  channel: str
  type: NotRequired[Literal['snapshot', 'update']]
  data: NotRequired[Any]


class MethodReply(TypedDict):
  """The reply to a `req_id`-correlated request: a trading-method call, or a
  subscribe/unsubscribe acknowledgement.
  """

  method: str
  req_id: int
  success: bool
  result: NotRequired[Any]
  error: NotRequired[str]
  time_in: NotRequired[str]
  time_out: NotRequired[str]


def channel_key(channel: str, pairs: Sequence[str]) -> str:
  """Identify a subscription within its connection, such as `book:BTC/USD,ETH/USD`."""
  return f'{channel}:{",".join(pairs)}' if pairs else channel


@dataclass
class SocketConnection(
  StreamsRpc[
    dict, MethodReply, Notification, Mapping[str, Any], MethodReply, MethodReply
  ]
):
  url: str = SPOT_WS_URL
  token_source: 'Callable[[], Awaitable[str]] | None' = None
  """Bound to `TokenCache.get(...)` by the owning `KrakenSocketClient`; `None` on the
  public connection.
  """
  routes: dict[str, str] = field(default_factory=dict, init=False, repr=False)
  """The subscription (a `channel_key`) of each `channel:pair`."""

  def connection_closed(self, ctx: Context):
    """Forget the closed connection's routes."""
    self.routes.clear()
    super().connection_closed(ctx)

  def decode(self, msg: str | bytes) -> Any:
    """Read one frame."""
    return json.loads(msg)

  async def pace(self):
    """Wait until the venue takes another request. Spot needs no wait: it answers a request
    over its rate with an error."""

  async def send(self, msg: dict):
    ws = await self.ws
    await ws.send(json.dumps(msg))

  async def rpc_send(self, id: int, req: dict, /):
    if self.token_source is not None:
      req = {
        **req,
        'params': {**req.get('params', {}), 'token': await self.token_source()},
      }
    await self.send({**req, 'req_id': id})

  def parse_msg(
    self, msg: str | bytes, /
  ) -> 'Message[MethodReply, Notification] | None':
    obj = self.decode(msg)
    if 'req_id' in obj:
      return Response(
        kind='response', id=obj['req_id'], response=cast(MethodReply, obj)
      )
    if 'channel' in obj:
      channel: str = obj['channel']
      match obj.get('data'):
        case [{'symbol': symbol}, *_]:  # A push never mixes pairs.
          channel = self.routes.get(channel_key(channel, [symbol]), channel)
        case []:  # The trade snapshot of a quiet pair, which it does not name.
          owners = {v for k, v in self.routes.items() if k.startswith(f'{channel}:')}
          if len(owners) == 1:
            channel = owners.pop()
      return Subscription(
        kind='subscription',
        channel=channel,
        notification=cast(Notification, obj),
      )
    return None

  def forget_routes(self, key: str):
    """Stop routing pushes to the subscription `key`."""
    self.routes = {k: v for k, v in self.routes.items() if v != key}

  async def request_subscription(
    self, channel: str, params: Mapping[str, Any] | None = None
  ) -> MethodReply:
    """Subscribe to one channel.

    Raises:
      RuntimeError: Another subscription has one of the pairs, with the same options.
    """
    if self.token_source is not None:
      await self.token_source()  # Cached first: if this fails, nothing was sent yet.
    await self.pace()  # Here for the same reason.
    params = params or {}
    pairs = params.get('symbol', [])
    key = channel_key(channel, pairs)
    routes = [channel_key(channel, [pair]) for pair in pairs]
    if taken := [route for route in routes if route in self.routes]:
      raise RuntimeError(f'Already subscribed to {", ".join(taken)}')
    self.routes.update(dict.fromkeys(routes, key))
    params = {'channel': channel, **params}
    try:
      reply = await self.rpc_request({'method': 'subscribe', 'params': params})
      if not reply['success']:
        raise_error([reply.get('error', f'subscribe "{channel}" failed')])
      return reply
    except BaseException:
      self.forget_routes(key)
      # Kraken may have taken it, or some of its pairs. Nobody waits for this reply.
      id = self.counter
      self.counter += 1
      await self.pace()
      with suppress(NetworkError, WebSocketException):
        await self.rpc_send(id, {'method': 'unsubscribe', 'params': params})
      raise

  async def request_unsubscription(
    self, channel: str, params: Mapping[str, Any] | None = None
  ) -> MethodReply:
    """Unsubscribe from one channel, also if the caller is cancelled while it waits."""
    params = params or {}

    async def unsubscribe() -> MethodReply:
      """Send the request in its turn."""
      await self.pace()
      return await self.rpc_request(
        {'method': 'unsubscribe', 'params': {'channel': channel, **params}}
      )

    # Before the request: once it is answered, the pairs may have a new subscription.
    self.forget_routes(channel_key(channel, params.get('symbol', [])))
    reply = await asyncio.shield(asyncio.ensure_future(unsubscribe()))
    if not reply['success']:
      raise_error([reply.get('error', f'unsubscribe "{channel}" failed')])
    return reply


@dataclass
class FuturesConnection(SocketConnection):
  """A connection to Kraken's unified WebSocket, for derivatives.

  It speaks Spot v2's protocol, plus an `asset_class` that every request names, except on
  the account-wide channels, which refuse it. Numbers keep the digits Kraken sent: the
  book's checksum is computed over them. Requests over Kraken's rate wait for their turn.
  """

  sent: deque[float] = field(
    default_factory=lambda: deque(maxlen=FUTURES_REQUESTS_PER_SECOND),
    init=False,
    repr=False,
  )
  """When the last requests were sent, by the event loop's clock."""
  turn: asyncio.Lock = field(default_factory=asyncio.Lock, init=False, repr=False)
  """Lets requests go one at a time, in the order they were made."""

  def connection_closed(self, ctx: Context):
    """Forget the closed connection's requests: Kraken counts each connection's."""
    self.sent.clear()
    super().connection_closed(ctx)

  async def pace(self):
    """Wait until Kraken's rate allows another request."""
    async with self.turn:
      now = asyncio.get_running_loop().time
      if len(self.sent) == FUTURES_REQUESTS_PER_SECOND:
        # Later than one second: requests can arrive closer together than they were sent.
        await asyncio.sleep(self.sent[0] + 1.2 - now())
      self.sent.append(now())

  def decode(self, msg: str | bytes) -> Any:
    """Read one frame, its decimal numbers as `Decimal`."""
    return json.loads(msg, parse_float=Decimal)

  async def rpc_send(self, id: int, req: dict, /):
    """Send a request for derivatives."""
    params = req.get('params', {})
    if params.get('channel') not in ACCOUNT_CHANNELS:
      req = {**req, 'params': {'asset_class': 'derivatives', **params}}
    await super().rpc_send(id, req)


@dataclass(kw_only=True)
class KrakenSocketClient(SocketClient):
  """Kraken WebSocket v2 client, for Spot or derivatives, owning connections, token auth
  and validation -- backs both `StreamEndpoint` (channel subscriptions) and `WsRpcEndpoint` (trading
  methods).
  """

  conn: SocketConnection = field(default_factory=SocketConnection)
  """For requests, and for subscriptions without options."""
  conns: dict[str, SocketConnection] = field(default_factory=dict, init=False)
  """For subscriptions with options: one for each set of them, connected on first use."""
  validate: bool = True

  @classmethod
  def new(
    cls,
    url: str = SPOT_WS_URL,
    *,
    connection: type[SocketConnection] = SocketConnection,
    token_cache: TokenCache | None = None,
    fetch_token: 'Callable[[], Awaitable[AuthResult]] | None' = None,
    validate: bool = True,
    timeout: timedelta = timedelta(seconds=10),
    ping_interval: timedelta = timedelta(seconds=30),
  ):
    """Build one connection. Thin: no environment lookup -- the root's `.new()` owns
    that.

    Args:
      url: `SPOT_WS_URL` for the public connection, `SPOT_WS_AUTH_URL` for the private
        one.
      connection: `FuturesConnection` for the unified WebSocket.
      token_cache: Set together with `fetch_token` for the private connection; both
        `None` for the public connection.
      fetch_token: Bound to the Spot HTTP client's `get_ws_token`.
    """
    token_source = None
    if token_cache is not None and fetch_token is not None:
      token_source = lambda: token_cache.get(fetch_token)  # noqa: E731
    conn = connection(
      url=url, timeout=timeout, ping_interval=ping_interval, token_source=token_source
    )
    return cls(conn=conn, validate=validate)

  def should_validate(self, validate: bool | None = None) -> bool:
    return self.validate if validate is None else validate

  async def __aenter__(self):
    await self.conn.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    await asyncio.gather(
      *(
        conn.__aexit__(exc_type, exc_value, traceback)
        for conn in (self.conn, *self.conns.values())
      )
    )

  def connection(self, options: Mapping[str, Any]) -> SocketConnection:
    """The connection for subscriptions with these options."""
    if not options:
      return self.conn
    key = json.dumps(options, sort_keys=True)
    if key not in self.conns:
      self.conns[key] = replace(self.conn)
    return self.conns[key]

  def subscribe(
    self,
    channel: str,
    params: Mapping[str, Any] | None = None,
    *,
    validator: validator[T] | None = None,
    validate: bool | None = None,
  ) -> StreamManager[T, Any, Any]:
    options = dict(params or {})
    pairs = options.pop('symbol', [])
    manager = self.connection(options).subscribe(
      channel_key(channel, pairs), params, request_channel=channel
    )
    if validator is None or not self.should_validate(validate):
      return cast(StreamManager[T, Any, Any], manager)
    return manager.map(validator)

  async def request(
    self,
    method: str,
    params: Mapping[str, Any] | None = None,
    *,
    validator: validator[T] | None = None,
    validate: bool | None = None,
  ) -> T:
    await self.conn.pace()
    reply = await self.conn.rpc_request(
      {'method': method, 'params': dict(params or {})}
    )
    if not reply['success']:
      raise_error([reply.get('error', f'"{method}" failed')])
    result = reply.get('result')
    if validator is not None and self.should_validate(validate):
      return validator.python(result)
    return cast(T, result)

  async def raw_request(
    self,
    method: str,
    params: Mapping[str, Any] | None = None,
    *,
    validator: validator[T] | None = None,
    validate: bool | None = None,
  ) -> T:
    await self.conn.pace()
    reply = await self.conn.rpc_request(
      {'method': method, 'params': dict(params or {})}
    )
    # `success` itself is absent from a whole-frame reply that has nothing to fail on --
    # `ping`'s real `pong` never carries it (see its endpoint spec's own notes) -- so a
    # missing key means success, and only an explicit `false` raises.
    if reply.get('success') is False:
      raise_error([reply.get('error', f'"{method}" failed')])
    if validator is not None and self.should_validate(validate):
      return validator.python(reply)
    return cast(T, reply)
