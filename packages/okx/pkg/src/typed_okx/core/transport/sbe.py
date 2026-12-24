"""WebSocket transport of the binary services: JSON to subscribe, and SBE for the rest."""

from typing_extensions import Any, Mapping

import httpx
from websockets.exceptions import InvalidStatus

from typed_core.exceptions import AuthError, NetworkError
from typed_core.ws.socket import Context
from typed_core.ws.streams_rpc import Message

from ..auth import auth_headers, ws_timestamp
from ..envelope import unwrap, unwrap_http
from ..sbe import decode, encode
from .ws import OkxSocket, Request

CHANNELS = {
  'BboTbtChannelEvent': 'bbo-tbt',
  'BooksL2TbtChannelEvent': 'books-l2-tbt',
  'BooksL2TbtExponentUpdateEvent': 'books-l2-tbt',
  'BooksL2TbtElpChannelEvent': 'books-l2-tbt-elp',
  'BooksL2TbtElpExponentUpdateEvent': 'books-l2-tbt-elp',
  'TradesChannelEvent': 'trades',
  'OrdersChannelEvent': 'orders',
  'FillsChannelEvent': 'fills',
}
"""Channel that pushes each message. The other messages are replies."""


class SbeSocket(OkxSocket):
  """One of OKX's binary WebSocket paths, where connecting is the login."""

  async def force_open(self) -> Context:
    """Connect with a fresh signature in the headers.

    Raises:
      AuthError: The client has no credentials, or OKX rejected them.
    """
    if self.credentials is None:
      raise AuthError('This needs credentials, but the client has none.')
    self.headers = auth_headers(
      self.credentials,
      timestamp=ws_timestamp(),
      method='GET',
      target='/users/self/verify',
      body='',
    )
    try:
      ctx = await super().force_open()
    except NetworkError as e:
      if isinstance(e.__cause__, InvalidStatus):
        refusal = e.__cause__.response
        unwrap_http(httpx.Response(refusal.status_code, content=bytes(refusal.body)))
      raise
    self.login_sent = True
    self.login_reply.set_result({'event': 'login'})
    return ctx

  async def ping(self, ws):
    """Send nothing: both sides ping with protocol frames, which `websockets` handles."""

  def channel_key(self, arg: Mapping[str, Any]) -> str:
    """Identify a subscription. `orders` and `fills` have one each, whatever its parameters,
    because their pushes do not repeat them."""
    if arg['channel'] in ('orders', 'fills'):
      return arg['channel']
    else:
      return super().channel_key(arg)

  async def rpc_send(self, id: int, req: Request, /):
    """Send a subscription as JSON, or an operation as SBE."""
    if req['op'] in ('subscribe', 'unsubscribe'):
      await super().rpc_send(id, req)
    else:
      args = req['args']
      fields = {'orders': args} if req['op'].endswith('Orders') else args[0]
      await self.send(encode(req['op'], {'id': id, **req['beside'], **fields}))

  async def operation(
    self, op: str, args: list[Any], *, beside: Mapping[str, Any]
  ) -> Any:
    """Run one operation, such as `PlaceOrder`, and return its whole reply.

    A reply without a `code` does not raise: OKX declares it optional when amending and
    canceling, and does not say what its absence means.
    """
    reply = await self.rpc_request(
      {'op': op, 'args': args, 'beside': beside, 'login': True}
    )
    results = reply.get('results', [])
    for detail in reply.pop('sMsgDetails', []):
      if detail['resultIndex'] in range(len(results)):
        results[detail['resultIndex']]['sMsg'] = detail['sMsg']
    items = [{**result, 'sCode': str(result['sCode'])} for result in results]
    unwrap({'code': reply.get('code', 0), 'msg': reply['msg'], 'data': items or reply})
    return reply

  def parse_msg(self, msg: str | bytes, /) -> Message[Any, Any] | None:
    """Route a JSON message as usual, and an SBE one by its name."""
    if isinstance(msg, str):
      return super().parse_msg(msg)
    name, message = decode(msg)
    if name in CHANNELS:
      arg = {'channel': CHANNELS[name], 'instIdCode': message['instIdCode']}
      return self.route(self.channel_key(arg), message)
    else:
      return {'kind': 'response', 'id': message.pop('id'), 'response': message}
