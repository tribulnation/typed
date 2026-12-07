"""WebSocket transport for KuCoin's order entry (`wss://wsapi.kucoin.com`).

Two connections speak the same request/reply protocol after different handshakes:

1. **UTA, `/v2/private`** (`streams.uta_trade`): connect with no query string, then send an
   `op: auth` frame first -- the same signature as the UTA push connection
   (`HMAC(secret, timestamp + 'POST/api/websocket/users/verify')`, HMAC-signed passphrase)
   plus `enable_ns`. KuCoin answers `{"sessionId", "data": "welcome", "pingInterval",
   "pingTimeout"}`, or an error frame `{"code", "msg", "inTime", "outTime"}` and a close.
   Any other first frame is refused (`400101 Expected op auth`).
2. **Classic, `/v1/private`** (`streams.trade_ws`): sign in the query string (`apikey`,
   millisecond `timestamp`, `sign = HMAC(secret, apikey + timestamp)`, signed `passphrase`,
   `enable_ns=true`). KuCoin then pushes a `{"sessionId", "timestamp"}` challenge, the
   client answers with the bare `HMAC(secret, <challenge text>)` (not JSON), and KuCoin
   sends the same welcome frame.

After that, each call is `{"id", "op", "args"}` (`id` at most 32 bytes, the whole frame at
most 1023 bytes) and each reply `{"code", "id", "op", "data" | "msg", "inTime", "outTime",
"userRateLimit" | "rateLimit"}`, correlated by `id` (`typed_core.ws.Rpc`), so concurrent
calls share one connection. `enable_ns` is always requested, so `inTime`/`outTime` are
nanoseconds. A non-success `code` raises through `envelope.raise_code`, exactly like REST,
so order rejections keep the codes callers already classify.

Keepalive is KuCoin's `{"id": "ping-<n>", "op": "ping", "timestamp"}` every 18 s (the
welcome frame's `pingInterval`); the answering `pong` is dropped. KuCoin may close the
connection at any time (load balancing, about once or twice a week): calls in flight then
fail with `NetworkError`, and the next call reconnects and re-authenticates.

References:
  - [UTA WebSocket introduction](https://www.kucoin.com/docs-new/websocket-api/introduction)
  - [UTA WebSocket Add Order](https://www.kucoin.com/docs-new/3470344w0)
  - [Classic WebSocket Add Order](https://www.kucoin.com/docs-new/3470252w0)
  - [WebSocket error codes](https://www.kucoin.com/docs-new/error-code/websocket)
"""

from typing_extensions import Any, Literal, Self, TypeVar
from dataclasses import dataclass, field
from datetime import timedelta
from urllib.parse import urlencode
import asyncio
import json as _json
import logging
import time

import websockets
from typed_core.exceptions import AuthError, BadRequest, NetworkError
from typed_core.validation import validator
from typed_core.ws import Rpc
from typed_core.ws.rpc import Response
from typed_core.ws.socket import Context

from ..auth import Credentials, sign
from ..endpoint.trade_ws import TradeWsClient
from ..envelope import frame_rate_limit, raise_code

T = TypeVar('T')

logger = logging.getLogger(__name__)

TRADE_WS_URL = 'wss://wsapi.kucoin.com'
"""Host of both order-entry connections."""
Mode = Literal['classic', 'uta']
"""Which connection: Classic (`/v1/private`) or Unified Trading Account (`/v2/private`)."""
PATHS: dict[Mode, str] = {'classic': '/v1/private', 'uta': '/v2/private'}
VERIFY_PATH = 'POST/api/websocket/users/verify'
"""Fixed method and path folded into the UTA authentication signature."""
PING_INTERVAL = timedelta(seconds=18)
"""The welcome frame's `pingInterval`. KuCoin drops a client pinging more than once a second."""
MAX_FRAME_BYTES = 1023
"""Largest request frame KuCoin accepts."""
SUCCESS = '200000'


def _dumps(msg: Any) -> str:
  return _json.dumps(msg, separators=(',', ':'))


def millis() -> str:
  """The current Unix time in milliseconds, as KuCoin signs it."""
  return str(int(time.time() * 1000))


def classic_query(credentials: Credentials, *, timestamp: str) -> dict[str, str]:
  """The signed query string of a Classic (`/v1/private`) connection.

  Args:
    credentials: API key, secret and passphrase.
    timestamp: Millisecond timestamp, signed and sent.
  """
  return {
    'apikey': credentials.api_key,
    'timestamp': timestamp,
    'sign': sign(credentials.api_secret, credentials.api_key + timestamp),
    'passphrase': sign(credentials.api_secret, credentials.api_passphrase),
    'enable_ns': 'true',
  }


def uta_auth_frame(credentials: Credentials, *, timestamp: str) -> dict[str, str]:
  """The `op: auth` frame that must open a UTA (`/v2/private`) connection.

  Args:
    credentials: API key, secret and passphrase.
    timestamp: Millisecond timestamp, signed and sent.
  """
  return {
    'op': 'auth',
    'kc-api-key': credentials.api_key,
    'kc-api-timestamp': timestamp,
    'kc-api-sign': sign(credentials.api_secret, timestamp + VERIFY_PATH),
    'kc-api-passphrase': sign(credentials.api_secret, credentials.api_passphrase),
    'enable_ns': 'true',
  }


def welcome(text: str) -> dict[str, Any]:
  """Check the frame that ends a handshake, returning it when it is KuCoin's welcome.

  Raises:
    AuthError: KuCoin refused the credentials or the session signature, or answered
      with something that is not a welcome frame.
    ApiError: KuCoin answered with another error code.
  """
  try:
    frame = _json.loads(text)
  except ValueError:
    frame = text
  if isinstance(frame, dict):
    if frame.get('data') == 'welcome':
      return frame
    if (code := frame.get('code')) is not None:
      raise_code(str(code), str(frame.get('msg', '')), frame)
  raise AuthError('KuCoin did not welcome the trade WebSocket connection', frame)


def challenge(text: str) -> str:
  """Check the first frame of a Classic handshake, returning it when it is the challenge.

  A refused query-string login is answered with an error frame where the
  `{"sessionId", "timestamp"}` challenge would be, so that frame must never be signed back.

  Raises:
    AuthError: KuCoin refused the credentials, or answered with something that is not a
      session challenge.
    ApiError: KuCoin answered with another error code.
  """
  try:
    frame = _json.loads(text)
  except ValueError:
    frame = text
  if isinstance(frame, dict):
    if 'sessionId' in frame and 'timestamp' in frame and 'code' not in frame:
      return text
    if (code := frame.get('code')) is not None:
      raise_code(str(code), str(frame.get('msg', '')), frame)
  raise AuthError('KuCoin did not send a trade WebSocket session challenge', frame)


async def send(ws: websockets.ClientConnection, text: str, *, what: str):
  """Send one frame, reporting a closing or closed connection as `NetworkError`.

  Raises:
    NetworkError: The connection was closing or closed.
  """
  try:
    await ws.send(text)
  except websockets.exceptions.WebSocketException as exc:
    raise NetworkError(f'Failed to send {what}: the connection dropped') from exc


@dataclass
class TradeSocket(Rpc[dict, dict]):
  """One authenticated order-entry connection, Classic or UTA.

  Opens lazily on the first call, authenticates before any call is sent, and correlates
  replies by `id`, so many calls can be in flight at once.
  """

  mode: Mode = field(default='uta', kw_only=True)
  credentials: Credentials | None = field(default=None, kw_only=True, repr=False)
  handshake: 'asyncio.Future[str] | None' = field(default=None, init=False, repr=False)
  """The next handshake frame, while one is awaited."""
  pings: int = field(default=0, init=False, repr=False)

  @property
  def endpoint(self) -> str:
    """The unsigned URL of this connection, safe to show."""
    return self.url.partition('?')[0]

  def on_msg(self, msg: str | bytes):
    """Hand a handshake frame to `force_open`; route everything else by `id`."""
    if self.handshake is not None and not self.handshake.done():
      self.handshake.set_result(msg.decode() if isinstance(msg, bytes) else msg)
    else:
      super().on_msg(msg)

  def parse_response(self, msg: str | bytes) -> Response[dict] | None:
    """A reply to one of this connection's calls, by its numeric `id`; pongs are dropped."""
    try:
      frame = _json.loads(msg)
    except ValueError:
      logger.warning('Unreadable KuCoin trade WebSocket frame: %r', msg)
      return
    if isinstance(frame, dict):
      id = frame.get('id')
      if isinstance(id, str) and id.isdigit():
        return {'id': int(id), 'reply': frame}
      elif frame.get('op') != 'pong':
        # An error KuCoin could not tie to a request (it failed before `id` was read).
        logger.warning('Uncorrelated KuCoin trade WebSocket frame: %s', frame)

  async def rpc_send(self, id: int, req: dict):
    """Send one call as `{"id", "op", "args"}`.

    Raises:
      BadRequest: The frame is longer than KuCoin's 1023 bytes; nothing was sent.
      NetworkError: The connection dropped while sending; the outcome is unknown.
    """
    text = _dumps({'id': str(id), 'op': req['op'], 'args': req['args']})
    if len(text.encode()) > MAX_FRAME_BYTES:
      raise BadRequest(
        f'{req["op"]} frame is {len(text.encode())} bytes; KuCoin accepts at most '
        f'{MAX_FRAME_BYTES}. Nothing was sent.'
      )
    ws = await self.ws
    await send(ws, text, what=req['op'])

  async def ping(self, ws):
    """KuCoin's application-level ping."""
    self.pings += 1
    await ws.send(
      _dumps({'id': f'ping-{self.pings}', 'op': 'ping', 'timestamp': int(millis())})
    )

  async def next_handshake_frame(self, ctx: Context) -> str:
    """Wait for the frame `on_msg` hands over, within the connection timeout.

    KuCoin refuses a login with an error frame and drops the connection right after it,
    so a frame that arrived before the drop is still returned, for the caller to raise
    its code: the listener first drains what the connection had received.

    Raises:
      NetworkError: The connection dropped before the frame, or KuCoin stayed silent.
    """
    handshake = self.handshake
    assert handshake is not None
    timeout = self.timeout.total_seconds()
    try:
      # Shielded, so a drop does not cancel the future the listener may still resolve.
      return await asyncio.wait_for(
        self.wait(asyncio.shield(handshake), ctx=ctx), timeout
      )
    except asyncio.TimeoutError as exc:
      raise NetworkError(
        f'KuCoin did not answer the trade WebSocket handshake at {self.endpoint}'
      ) from exc
    except NetworkError:
      if not handshake.done():
        await asyncio.wait([ctx.listener], timeout=timeout)
      if handshake.done() and not handshake.cancelled():
        return handshake.result()
      raise

  async def force_open(self):
    """Connect and authenticate before any call can use the connection.

    Raises:
      AuthError: There are no credentials, or KuCoin refused them.
      NetworkError: Connecting failed, or the handshake did not complete.
    """
    if self.credentials is None:
      raise AuthError(
        'KuCoin order entry over WebSocket requires credentials; build the client with '
        '`KuCoin.new(api_key=..., api_secret=..., api_passphrase=...)`.'
      )
    endpoint = self.endpoint
    loop = asyncio.get_running_loop()
    self.handshake = loop.create_future()
    timestamp = millis()
    if self.mode == 'classic':
      query = classic_query(self.credentials, timestamp=timestamp)
      self.url = f'{endpoint}?{urlencode(query)}'
    ctx: Context | None = None
    failed = NetworkError(f'Failed to connect to {endpoint}')
    try:
      ctx = await super().force_open()
    except NetworkError as exc:
      # The base message names `self.url`, which carries the signatures: report the
      # unsigned endpoint instead, raised outside this block so the original is not
      # chained as its context.
      failed.__cause__ = exc.__cause__
    finally:
      self.url = endpoint
    if ctx is None:
      self.handshake = None
      raise failed
    try:
      if self.mode == 'classic':
        text = challenge(await self.next_handshake_frame(ctx))
        self.handshake = loop.create_future()
        await send(
          ctx.ws, sign(self.credentials.api_secret, text), what='the session signature'
        )
      else:
        frame = uta_auth_frame(self.credentials, timestamp=timestamp)
        await send(ctx.ws, _dumps(frame), what='the auth frame')
      welcome(await self.next_handshake_frame(ctx))
    except BaseException:
      await self.close(ctx)
      raise
    finally:
      self.handshake = None
    return ctx


@dataclass(kw_only=True)
class TradeSocketClient(TradeWsClient):
  """Order entry over one `TradeSocket`, validating each reply frame."""

  conn: TradeSocket
  validate: bool = True
  reply_timeout: timedelta = timedelta(seconds=10)
  """How long a sent call waits for its reply before failing with `NetworkError`."""

  @classmethod
  def new(
    cls,
    *,
    mode: Mode,
    credentials: Credentials | None,
    validate: bool = True,
    url: str = TRADE_WS_URL,
    timeout: timedelta = timedelta(seconds=10),
  ) -> Self:
    """Build the (unopened) connection.

    Args:
      mode: Classic (`/v1/private`) or UTA (`/v2/private`).
      credentials: The client's credentials; `None` for a public client, whose every
        call then raises `AuthError`.
      validate: Validate reply frames by default.
      url: Host override (a dedicated host, or for tests); the mode's path is appended.
      timeout: Connect, handshake and reply timeout.
    """
    conn = TradeSocket(
      url.rstrip('/') + PATHS[mode],
      mode=mode,
      credentials=credentials,
      timeout=timeout,
      ping_interval=PING_INTERVAL,
    )
    return cls(conn=conn, validate=validate, reply_timeout=timeout)

  def should_validate(self, validate: bool | None = None) -> bool:
    """Per-call override of the client-level `validate` default."""
    return self.validate if validate is None else validate

  async def __aenter__(self) -> Self:
    await self.conn.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    await self.conn.__aexit__(exc_type, exc_value, traceback)

  async def open(self):
    """Connect and authenticate now, rather than on the first call.

    Nothing has been sent when this fails, so a caller can fall back to REST safely.

    Raises:
      AuthError: There are no credentials, or KuCoin refused them.
      NetworkError: Connecting failed, or the handshake did not complete.
    """
    await self.conn.open()

  async def authed_request(
    self,
    op: str,
    args: Any = None,
    *,
    validator: 'validator[T] | None' = None,
    validate: bool | None = None,
  ) -> T:
    """Send one `{id, op, args}` frame and return its reply frame.

    A failure to connect or authenticate happens before anything is sent. Once the
    frame may have been sent, a dropped connection or a missing reply raises
    `NetworkError`, and the outcome is unknown.

    Raises:
      AuthError: There are no credentials, or KuCoin refused them.
      BadRequest: The frame is too long (nothing sent), or KuCoin rejected the request.
      NetworkError: The connection failed, or no reply came within `reply_timeout`.
      RateLimited: KuCoin throttled the request; the `RateLimit` is the last argument.
      ApiError: KuCoin answered with another non-success code.
    """
    await self.open()
    try:
      frame = await asyncio.wait_for(
        self.conn.rpc_request({'op': op, 'args': args if args is not None else {}}),
        self.reply_timeout.total_seconds(),
      )
    except asyncio.TimeoutError as exc:
      raise NetworkError(
        f'No reply to {op} within {self.reply_timeout.total_seconds():g}s; the outcome '
        'is unknown.'
      ) from exc
    return self.result(frame, validator, validate=validate)

  def result(
    self,
    frame: dict,
    validator: 'validator[T] | None' = None,
    *,
    validate: bool | None = None,
  ) -> T:
    """Raise a non-success reply; validate a successful one.

    Raises:
      ApiError: `code` is not `"200000"` (or one of its subclasses, per `raise_code`).
    """
    if (code := frame.get('code')) != SUCCESS:
      quota = frame.get('userRateLimit', frame.get('rateLimit'))
      raise_code(
        str(code), str(frame.get('msg', '')), frame, limits=frame_rate_limit(quota)
      )
    if validator is not None and self.should_validate(validate):
      return validator.python(frame)
    return frame  # type: ignore[return-value]
