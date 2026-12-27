"""WebSocket transport: login, subscriptions and operations over one connection."""

from typing_extensions import Any, ClassVar, Literal, Mapping, NotRequired, TypedDict
from dataclasses import dataclass, field
import asyncio
import logging
import re

import orjson
from websockets.exceptions import WebSocketException

from typed_core.exceptions import AuthError, NetworkError, ValidationError
from typed_core.ws import StreamsRpc
from typed_core.ws.socket import Context
from typed_core.ws.streams_rpc import Message

from ..auth import Credentials, event_signature, login_payload, timestamp
from ..envelope import error, loads

logger = logging.getLogger(__name__)


class Request(TypedDict):
  """One frame to send, before it gets its identifier."""

  channel: str
  event: Literal['subscribe', 'unsubscribe', 'api', 'login']
  payload: Any
  """`None` to send none."""
  headers: NotRequired[Mapping[str, str]]
  """Headers of an operation."""
  private: NotRequired[bool]
  """Whether a subscription needs credentials. Operations always do."""


class Subscription(TypedDict):
  """What to subscribe to."""

  channel: str
  payload: Any
  private: bool
  """Whether it needs credentials."""
  field: str | None
  """Field of the pushes that names what was subscribed to."""
  values: list[str]
  """What that field holds. Empty for everything in the channel."""


def payload_key(frame: Mapping[str, Any]) -> str:
  """Identify a subscription request by its content."""
  payload = orjson.dumps(frame.get('payload')).decode()
  return f'{frame["event"]} {frame["channel"]} {payload}'


def covered(channel: str, values: set[str | None]) -> set[str | None]:
  """The values, and the underlyings of options contracts, which can be subscribed to instead:
  `BTC_USDT` for `BTC_USDT-20261225-90000-C`."""
  if channel.startswith('options.'):
    return values | {value.partition('-')[0] for value in values if value is not None}
  else:
    return values


@dataclass
class GateSocket(StreamsRpc[Request, Any, Any, Subscription, Any, Any]):
  """One of Gate's WebSockets.

  Connects on first use. Private subscriptions carry their own signature, and the first
  operation logs the connection in. A dropped connection fails whatever was using it, and the
  next request opens another one. Subscriptions are not restored: their streams raise
  `NetworkError`.
  """

  data: ClassVar[str] = 'result'
  """Field of a push that holds its data."""

  counter: int = field(default=1, init=False, repr=False)
  """Identifier of the next request. Some WebSockets do not echo a zero."""
  credentials: Credentials | None = field(kw_only=True, default=None)
  """`None` allows only public channels."""
  logging_in: 'asyncio.Task[Any] | None' = field(default=None, init=False, repr=False)
  """Login of the current connection, once something needed it."""
  unanswered: dict[str, int] = field(default_factory=dict, init=False, repr=False)
  """Subscription requests by `payload_key`, since not every WebSocket echoes their `id`."""
  fields: dict[str, str | None] = field(default_factory=dict, init=False, repr=False)
  """`Subscription.field` of each channel."""
  routes: dict[tuple[str, str | None], str] = field(
    default_factory=dict, init=False, repr=False
  )
  """Subscription that gets each push, by channel and value of that field. `None` stands for
  everything in the channel."""

  async def force_open(self) -> Context:
    """Connect, with no login yet."""
    ctx = await super().force_open()
    self.logging_in = None
    return ctx

  def connection_closed(self, ctx: Context):
    """Forget what belonged to the closed connection."""
    self.routes.clear()
    self.unanswered.clear()
    super().connection_closed(ctx)

  def on_msg(self, msg: str | bytes):
    """Deliver one message. One that cannot be read ends the connection, since it may have
    been the reply or the push that somebody waits for."""
    try:
      super().on_msg(msg)
    except (AttributeError, LookupError, TypeError, ValueError) as e:
      raise NetworkError('Gate sent a message that cannot be read') from e

  def key(self) -> Credentials:
    """The credentials.

    Raises:
      AuthError: The client has none.
    """
    if self.credentials is None:
      raise AuthError('This needs credentials, but the client has none.')
    return self.credentials

  async def login(self, channel: str):
    """Log the current connection in, unless it already is.

    Everything that waits for a login shares it. After a failed one, the next request tries
    again.

    Args:
      channel: Channel of the operation that needs it.
    """
    task = self.logging_in
    if task is None or (task.done() and task.exception() is not None):
      task = asyncio.create_task(self.request_login(channel))
      self.logging_in = task
    # Shared, so none of those waiting may cancel it.
    await asyncio.shield(task)

  async def request_login(self, channel: str):
    """Send a login and check its reply."""
    product, _, _ = channel.partition('.')
    self.unwrap(
      await self.rpc_request(
        {'channel': f'{product}.login', 'event': 'login', 'payload': None}
      )
    )

  async def rpc_send(self, id: int, req: Request, /):
    """Send a request under `id`, once the connection is ready for it."""
    if req['event'] == 'api':
      await self.login(req['channel'])
    ws = await self.ws
    try:
      await ws.send(orjson.dumps(self.frame(id, req)).decode())
    except WebSocketException as e:
      raise NetworkError('Error sending message') from e

  def frame(self, id: int, req: Request) -> dict[str, Any]:
    """Build the frame of a request."""
    channel, event, payload = req['channel'], req['event'], req['payload']
    now = timestamp()
    if event == 'login':
      login = login_payload(self.key(), timestamp=now, channel=channel)
      payload = {'req_id': str(id), **login}
      return {'time': now, 'channel': channel, 'event': 'api', 'payload': payload}
    elif event == 'api':
      payload = {'req_id': str(id), 'req_param': payload}
      if headers := req.get('headers'):
        payload['req_header'] = headers
      return {'time': now, 'channel': channel, 'event': 'api', 'payload': payload}
    frame = {'time': now, 'id': id, 'channel': channel, 'event': event}
    if payload is not None:
      frame['payload'] = payload
    if req.get('private'):
      key = self.key()
      signature = event_signature(key, timestamp=now, channel=channel, event=event)
      frame['auth'] = {'method': 'api_key', 'KEY': key.api_key, 'SIGN': signature}
    self.unanswered[payload_key(frame)] = id
    return frame

  async def rpc_request(self, request: Request) -> Any:
    """Send `request` and wait for its reply, at most `timeout` once connected.

    Raises:
      ApiError: The request needed a login and Gate rejected it, usually an `AuthError`.
      NetworkError: The connection dropped or no reply arrived in time. The request may have
        been executed.
    """
    await self.ctx
    try:
      return await asyncio.wait_for(
        super().rpc_request(request), self.timeout.total_seconds()
      )
    except asyncio.TimeoutError as e:
      raise NetworkError(f'No reply to {request["channel"]!r} in {self.timeout}') from e

  async def operation(
    self, channel: str, params: Any, *, headers: Mapping[str, str]
  ) -> Any:
    """Run one operation, such as `spot.order_place`, and return its result.

    Raises:
      ValidationError: The reply cannot be read. The request may have been executed.
    """
    try:
      return self.unwrap(
        await self.rpc_request(
          {'channel': channel, 'event': 'api', 'payload': params, 'headers': headers}
        )
      )
    except (AttributeError, LookupError, TypeError, ValueError) as e:
      raise ValidationError(f'Cannot read the reply to {channel!r}') from e

  def unwrap(self, reply: Any) -> Any:
    """Return the result of an operation or a login, or raise its error."""
    status, data = int(reply['header']['status']), reply['data']
    if (errs := data.get('errs')) is not None:
      raise error(errs['label'], errs.get('message', ''), status=status)
    elif status != 200:
      raise error('', data, status=status)
    return data['result']

  def check(self, ack: Any):
    """Raise the error of a rejected subscription."""
    if (failure := ack.get('error')) is not None:
      raise error(str(failure['code']), failure['message'])

  async def request_subscription(
    self, channel: str, params: Subscription | None = None
  ) -> Any:
    """Subscribe to one channel and return the acknowledgement."""
    # Optional in `StreamsRpc`, but the client always passes them.
    assert params is not None
    self.add_routes(channel, params)
    return await self.change_subscription('subscribe', params)

  async def request_unsubscription(
    self, channel: str, params: Subscription | None = None
  ) -> Any:
    """Unsubscribe from one channel and return the acknowledgement."""
    assert params is not None
    return await self.change_subscription('unsubscribe', params)

  async def change_subscription(
    self, event: Literal['subscribe', 'unsubscribe'], params: Subscription
  ) -> Any:
    """Subscribe or unsubscribe, raising if Gate rejects it."""
    ack = await self.rpc_request(
      {
        'channel': params['channel'],
        'event': event,
        'payload': params['payload'],
        'private': params['private'],
      }
    )
    self.check(ack)
    return ack

  def add_routes(self, name: str, params: Subscription):
    """Send the pushes of a new subscription to `name`.

    Raises:
      RuntimeError: Another subscription gets some of them already. Pushes do not tell which
        of the two they are for.
    """
    pushed = params['channel']
    values: set[str | None] = {*params['values']} or {None}
    live = {
      value
      for (channel, value), owner in self.routes.items()
      if channel == pushed and owner != name and owner in self.subscriptions
    }
    if live and (
      None in live | values
      or live & covered(pushed, values)
      or values & covered(pushed, live)
    ):
      raise RuntimeError(f'Already subscribed to some of the pushes of {name!r}')
    self.fields[pushed] = params['field']
    for value in values:
      self.routes[pushed, value] = name

  def parse_msg(self, msg: str | bytes, /) -> Message[Any, Any] | None:
    """Route one incoming message to the request or subscription it belongs to."""
    frame = loads(msg)
    if 'header' in frame:
      # Placing an order is answered twice: when Gate receives it, and with its result.
      if not frame.get('ack'):
        return {'kind': 'response', 'id': int(frame['request_id']), 'response': frame}
    elif frame.get('event') in ('subscribe', 'unsubscribe'):
      return self.parse_acknowledgement(frame, frame.get('id'))
    elif frame['channel'].endswith('.system'):
      logger.warning('Notice from Gate: %s', frame)
    else:
      return self.parse_push(frame)

  def parse_acknowledgement(self, frame: Any, id: Any) -> Message[Any, Any] | None:
    """Find the request that an acknowledgement answers, which may not echo its `id`."""
    known = self.unanswered.pop(payload_key(frame), None)
    if (id := id or known) is not None:
      return {'kind': 'response', 'id': int(id), 'response': frame}

  def parse_push(self, frame: Any) -> Message[Any, Any] | None:
    """Deliver a push to every subscription that has a row in it, or log that none has."""
    # The pushes of `stock.tickers` name either that channel or `tspot.tickers`.
    channel = re.sub('^tspot', 'stock', frame['channel'])
    data = frame[self.data]
    name = self.fields.get(channel)
    rows = data if isinstance(data, list) else [data]
    values: set[str | None] = {str(row[name]) for row in rows if name in row}
    found = {self.routes.get((channel, v)) for v in covered(channel, values) | {None}}
    owners = [owner for owner in self.subscriptions if owner in found]
    for owner in owners[1:]:
      self.subscriptions[owner].put_nowait(frame)
    if owners:
      return {'kind': 'subscription', 'channel': owners[0], 'notification': frame}
    elif found == {None}:
      # Others belong to a subscription that is being closed.
      logger.warning('Dropped a push of %s that matches no subscription', channel)
