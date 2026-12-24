"""WebSocket transport: login, subscriptions and operations over one connection."""

from typing_extensions import Any, Literal, Mapping, TypedDict
from dataclasses import dataclass, field
from datetime import timedelta
import asyncio
import logging

import orjson
from websockets.exceptions import WebSocketException

from typed_core.exceptions import ApiError, AuthError, NetworkError
from typed_core.util import Stream
from typed_core.ws import StreamsRpc
from typed_core.ws.socket import Context
from typed_core.ws.streams_rpc import Message

from ..auth import Credentials, login_args
from ..envelope import error, unwrap, validate_envelope

logger = logging.getLogger(__name__)


class Request(TypedDict):
  """One frame to send, before it gets its `id`."""

  op: str
  args: list[Any]
  beside: Mapping[str, Any]
  """Fields that go next to `op` and `args`."""
  login: bool
  """Whether the connection must be logged in first."""


class Subscription(TypedDict):
  """What to subscribe to."""

  arg: Mapping[str, Any]
  """The channel and its parameters."""
  login: bool
  """Whether the connection must be logged in first."""


def echoed_id(msg: str) -> str | None:
  """The `id` inside the rejected frame that error `60012` repeats in its message."""
  _, _, echoed = msg.partition(': ')
  try:
    frame = orjson.loads(echoed)
  except orjson.JSONDecodeError:
    pass
  else:
    if isinstance(frame, dict):
      return frame.get('id')


def login_error(frame: Any) -> ApiError | None:
  """The exception for the reply to a login, or `None` if it succeeded."""
  if frame['event'] == 'error':
    return error(frame['code'], summary(frame))


def summary(frame: Any) -> str:
  """An error's message without the rejected frame it may repeat, such as a whole order or,
  for a login, the passphrase."""
  return frame['msg'].partition(': {')[0]


def push(frame: Any) -> Any:
  """Return a pushed message, raising if it ends the subscription instead."""
  if frame.get('event') == 'channel-conn-count-error':
    raise ApiError('OKX ended the subscription: too many connections to it', frame)
  return frame


@dataclass
class OkxSocket(StreamsRpc[Request, Any, Any, Subscription, Any, Any]):
  """One of OKX's WebSocket paths.

  Connects on first use, and logs in on the first request that needs it, once per connection.
  A dropped connection fails whatever was using it, and the next request opens and logs in
  another one. Subscriptions are not restored: their streams raise `NetworkError`.
  """

  credentials: Credentials | None = field(kw_only=True, default=None)
  """`None` allows only public channels."""
  ping_interval: timedelta = field(kw_only=True, default=timedelta(seconds=20))
  """OKX closes a connection that has been silent for 30 seconds."""
  login_reply: 'asyncio.Future[Any]' = field(init=False, repr=False)
  """Reply to the login of the current connection, replaced when a new one opens."""
  login_sent: bool = field(default=False, init=False, repr=False)
  """Whether the current connection has sent its login."""
  received: bool = field(default=False, init=False, repr=False)
  """Whether anything arrived since the last ping, or since connecting."""

  async def force_open(self) -> Context:
    """Connect, with nothing sent or received yet."""
    ctx = await super().force_open()
    self.login_reply = asyncio.Future()
    self.login_sent = False
    self.received = True
    return ctx

  def channel_key(self, arg: Mapping[str, Any]) -> str:
    """Identify a subscription by its argument, as sent, acknowledged or pushed.

    OKX adds `uid` to the pushes of private channels, leaves `extraParams` out of the
    acknowledgement, and may leave `instFamily` out of the pushes when there is an `instId`,
    which already implies it.
    """
    ignored = {'channel', 'uid', 'extraParams'}
    if 'instId' in arg:
      ignored.add('instFamily')
    params = sorted(
      f'{key}={value}' for key, value in arg.items() if key not in ignored
    )
    return '?'.join([arg['channel'], *params])

  async def ping(self, ws):
    """Send OKX's text ping, answered with a text pong.

    Raises:
      NetworkError: Nothing arrived since the previous ping, not even its pong.
    """
    if not self.received:
      raise NetworkError(f'OKX sent nothing in {self.ping_interval}, not even a pong')
    self.received = False
    await ws.send('ping')

  def on_msg(self, msg: str | bytes):
    """Deliver one message. One that cannot be read ends the connection, since it may have
    been the reply or the push that somebody waits for."""
    self.received = True
    try:
      if msg != 'pong':
        super().on_msg(msg)
    except (AttributeError, LookupError, TypeError, ValueError) as e:
      raise NetworkError('OKX sent a message that cannot be read') from e

  async def send(self, frame: object):
    """Send one frame on the current connection: bytes as they are, and the rest as JSON."""
    ws = await self.ws
    try:
      await ws.send(frame if isinstance(frame, bytes) else orjson.dumps(frame).decode())
    except WebSocketException as e:
      raise NetworkError('Error sending message') from e

  async def login(self):
    """Log the current connection in, or wait for its login if already sent.

    Raises:
      AuthError: The client has no credentials, or OKX rejected them.
      ApiError: OKX refused the login for another reason, such as too many requests.
    """
    if self.credentials is None:
      raise AuthError('This needs credentials, but the client has none.')
    reply = self.login_reply
    if not self.login_sent:
      self.login_sent = True
      await self.send({'op': 'login', 'args': [login_args(self.credentials)]})
    # Shared by every request waiting for the login, so none of them may cancel it.
    if exc := login_error(await asyncio.shield(reply)):
      raise exc

  async def rpc_send(self, id: int, req: Request, /):
    """Send a request under `id`, logging in first if it needs it."""
    if req['login']:
      await self.login()
    frame = {'id': str(id), 'op': req['op'], **req['beside'], 'args': req['args']}
    await self.send(frame)

  async def rpc_request(self, request: Request) -> Any:
    """Send `request` and wait for its reply, at most `timeout` once connected.

    A connection whose login was rejected or never answered is closed, so that the next
    request starts over on a new one.

    Raises:
      ApiError: The request needed a login and OKX rejected it, usually an `AuthError`.
      NetworkError: The connection dropped or no reply arrived in time. The request may have
        been executed.
    """
    ctx = await self.ctx
    login = self.login_reply
    try:
      return await asyncio.wait_for(
        super().rpc_request(request), self.timeout.total_seconds()
      )
    except asyncio.TimeoutError as e:
      if request['login'] and not login.done():
        # Closing politely would wait for a peer that already failed to answer.
        ctx.ws.transport.abort()
        await self.close(ctx)
      raise NetworkError(f'No reply to {request["op"]!r} in {self.timeout}') from e
    except (ApiError, NetworkError):
      # OKX closes the connection right after rejecting a login, which can hide the reason.
      if request['login'] and login.done() and (exc := login_error(login.result())):
        await self.close(ctx)
        raise exc from None
      raise

  async def operation(
    self, op: str, args: list[Any], *, beside: Mapping[str, Any]
  ) -> Any:
    """Run one operation, such as `order`, and return the `data` of its reply."""
    reply = await self.rpc_request(
      {'op': op, 'args': args, 'beside': beside, 'login': True}
    )
    envelope = validate_envelope(reply)
    envelope['msg'] = summary(envelope)
    return unwrap(envelope)

  async def _subscribe_impl(
    self, channel: str, params: Subscription | None = None, **options: Any
  ) -> Stream[Any, Any, Any]:
    """Subscribe to one channel.

    Raises:
      ApiError: OKX rejected the subscription, or the login it needed.
      NetworkError: The connection dropped or no reply arrived in time.
    """
    # Optional in `StreamsRpc`, but the client always passes them.
    assert params is not None
    await self.ctx
    login = self.login_reply
    try:
      return await super()._subscribe_impl(channel, params, **options)
    except NetworkError:
      # `StreamsRpc` reports the closed connection before `rpc_request` can give the reason.
      if params['login'] and login.done() and (exc := login_error(login.result())):
        raise exc from None
      raise

  async def request_subscription(
    self, channel: str, params: Subscription | None = None
  ) -> Any:
    """Subscribe to one channel and return the acknowledgement."""
    reply = await self.change_subscription('subscribe', params)
    if self.channel_key(reply['arg']) != channel:
      # OKX drops parameters it does not know, and its pushes would match no subscription.
      raise ApiError(f'OKX subscribed to something else than {channel!r}', reply)
    return reply

  async def request_unsubscription(
    self, channel: str, params: Subscription | None = None
  ) -> Any:
    """Unsubscribe from one channel and return the acknowledgement."""
    return await self.change_subscription('unsubscribe', params)

  async def change_subscription(
    self, op: Literal['subscribe', 'unsubscribe'], params: Subscription | None
  ) -> Any:
    """Subscribe or unsubscribe, raising if OKX rejects it."""
    # Optional in `StreamsRpc`, but the client always passes them.
    assert params is not None
    reply = await self.rpc_request(
      {'op': op, 'args': [params['arg']], 'beside': {}, 'login': params['login']}
    )
    if reply.get('event') == 'error':
      raise error(reply['code'], summary(reply))
    return reply

  def parse_msg(self, msg: str | bytes, /) -> Message[Any, Any] | None:
    """Route one incoming message to the subscription, request or login it belongs to."""
    frame = orjson.loads(msg)
    match frame.get('event'):
      case None if 'arg' in frame:
        arg = frame['arg']
        key = self.channel_key(arg)
        if arg.get('instType') == 'ANY':
          # The grid channels add it to subscriptions without an `instType`.
          alias = self.channel_key({k: v for k, v in arg.items() if k != 'instType'})
        else:
          # The docs show pushes with the concrete type for a subscription to `ANY`.
          alias = self.channel_key({**arg, 'instType': 'ANY'})
        if key not in self.subscriptions and alias in self.subscriptions:
          key = alias
        return self.route(key, frame)
      case 'login':
        self.resolve_login(frame)
      case 'error' if not frame.get('id'):
        return self.parse_anonymous_error(frame)
      case 'notice':
        logger.warning('Notice from OKX: %s', frame)
      case 'channel-conn-count-error':
        ended = [k for k in self.subscriptions if k.split('?')[0] == frame['channel']]
        for key in ended:
          self.subscriptions.pop(key).put_nowait(frame)
      case _ if 'id' in frame:
        return {'kind': 'response', 'id': int(frame['id']), 'response': frame}

  def route(self, key: str, push: Any) -> Message[Any, Any]:
    """Hand a push to its subscription, or log that it has none."""
    if key not in self.subscriptions:
      logger.warning('Dropped a push that matches no subscription: %s', key)
    return {'kind': 'subscription', 'channel': key, 'notification': push}

  def parse_anonymous_error(self, frame: Any) -> Message[Any, Any] | None:
    """Find who an error without `id` belongs to.

    If it cannot be told, every pending request fails with `NetworkError`, whose meaning is
    that the outcome is unknown: reporting an order as rejected could be wrong.
    """
    if (id := echoed_id(frame['msg'])) is not None:
      return {'kind': 'response', 'id': int(id), 'response': frame}
    elif self.login_sent and not self.login_reply.done():
      self.resolve_login(frame)
    else:
      exc = NetworkError(
        'OKX reported an error without naming the request',
        frame['code'],
        summary(frame),
      )
      logger.error('%s', exc)
      for reply in self.replies.values():
        if not reply.done():
          reply.set_exception(exc)

  def resolve_login(self, frame: Any):
    """Hand the login's reply to the requests waiting for it."""
    if not self.login_reply.done():
      self.login_reply.set_result(frame)
