"""WebSocket transport of the private CrossEx connection, which has its own protocol."""

from typing_extensions import Any, ClassVar
from dataclasses import dataclass

from typed_core.ws.streams_rpc import Message

from ..auth import event_signature, timestamp
from ..envelope import UNSETTLED_CODES, error, loads
from .ws import GateSocket, Request, payload_key

SUCCESS = '100000'


@dataclass
class CrossexSocket(GateSocket):
  """The private CrossEx WebSocket. Everything needs a login, subscriptions included."""

  data: ClassVar[str] = 'payload'

  async def request_login(self, channel: str):
    """Send a login and check its reply."""
    self.unwrap(
      await self.rpc_request({'channel': '', 'event': 'login', 'payload': None})
    )

  async def rpc_send(self, id: int, req: Request, /):
    """Send a request under `id`, once the connection is logged in."""
    if req['event'] in ('subscribe', 'unsubscribe'):
      await self.login(req['channel'])
    await super().rpc_send(id, req)

  def frame(self, id: int, req: Request) -> dict[str, Any]:
    """Build the frame of a request."""
    now, event, payload = timestamp(), req['event'], req['payload']
    frame: dict[str, Any] = {'time': now, 'event': event, 'request_id': str(id)}
    if event == 'login':
      key = self.key()
      signature = event_signature(key, timestamp=now, channel='', event=event)
      payload = {'method': 'api_key', 'api_key': key.api_key, 'sign': signature}
    else:
      frame['channel'] = req['channel']
    frame['payload'] = payload
    if event in ('subscribe', 'unsubscribe'):
      self.unanswered[payload_key(frame)] = id
    return frame

  def unwrap(self, reply: Any) -> Any:
    """Return the result of an operation or a login, or raise its error."""
    self.check(reply)
    return reply.get('payload')

  def check(self, ack: Any):
    """Raise the error of a rejected request."""
    result = ack['result']
    if (code := result['code']) != SUCCESS:
      # A timeout can have a label, but only its code tells that it is one.
      label = code if code in UNSETTLED_CODES else result.get('label') or code
      raise error(label, result['message'])

  def parse_msg(self, msg: str | bytes, /) -> Message[Any, Any] | None:
    """Route one incoming message to the request or subscription it belongs to."""
    frame = loads(msg)
    id, payload = frame.get('request_id'), frame.get('payload')
    # Pushes have the event `subscribe` too, but hold an object.
    if frame.get('event') in ('subscribe', 'unsubscribe') and isinstance(payload, list):
      return self.parse_acknowledgement(frame, id)
    elif id is not None:
      return {'kind': 'response', 'id': int(id), 'response': frame}
    else:
      return self.parse_push(frame)
