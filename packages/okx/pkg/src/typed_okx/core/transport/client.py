"""The transport behind every endpoint: one HTTP host and six WebSocket paths."""

from typing_extensions import Any, Literal, Mapping, Self, TypeVar, cast
from dataclasses import dataclass
from types import UnionType
import asyncio
import re

import pydantic

from typed_core.exceptions import BadRequest
from typed_core.util import StreamManager
from typed_core.validation import validator

from ..auth import Credentials
from ..endpoint.rpc import RpcClient, RpcMeta
from ..endpoint.stream import SocketName, StreamClient, StreamMeta
from ..sites import DEMO, PRODUCTION, Site
from .http import HttpTransport
from .sbe import SbeSocket
from .ws import OkxSocket, push

T = TypeVar('T')

SOCKETS: dict[SocketName, type[OkxSocket]] = {
  'public': OkxSocket,
  'private': OkxSocket,
  'business': OkxSocket,
  'public-sbe': SbeSocket,
  'trade-sbe': SbeSocket,
  'private-sbe': SbeSocket,
}


def dump(request: object | None, request_type: type | UnionType | None) -> Any:
  """Convert a request to JSON values through its declared type. Without one, no parameters.

  Raises:
    BadRequest: The request does not match its type. Nothing was sent.
  """
  if request is None:
    return {}
  # A union of request types is a `UnionType`, which `validator` accepts but does not declare.
  declared = validator(cast(type, request_type or type(request))).adapter
  try:
    # Serializing alone would drop a misspelled field, such as a stop loss.
    return declared.dump_python(
      declared.validate_python(request, extra='forbid'), mode='json'
    )
  except pydantic.ValidationError as error:
    # A `value_error` comes from the timestamp parser, whose text quotes the input.
    problem = '; '.join(
      f'{".".join(map(str, e["loc"]))}: '
      + ('Invalid timestamp' if e['type'] == 'value_error' else e['msg'])
      for e in error.errors(include_input=False, include_url=False)
    )
  # Raised out here, without the original error, which quotes the input: that can hold
  # addresses and names.
  raise BadRequest(f'Invalid request, not sent: {problem}')


@dataclass(kw_only=True)
class OkxClient(RpcClient, StreamClient):
  """Sends requests over HTTP or WebSocket, and subscribes to channels.

  Every connection opens on first use, so an unused one costs nothing.
  """

  http: HttpTransport
  sockets: Mapping[SocketName, OkxSocket]
  validate: bool = True
  """Whether to validate responses, unless a call says otherwise."""

  @classmethod
  def new(
    cls,
    *,
    site: Site,
    demo: bool,
    credentials: Credentials | None,
    validate: bool,
  ) -> Self:
    """Build the transport for one site.

    Args:
      site: Site where the account was registered.
      demo: Use demo trading.
      credentials: API key, or `None` for public data only.
      validate: Whether to validate responses by default.
    """
    hosts = (DEMO if demo else PRODUCTION)[site]
    return cls(
      http=HttpTransport(base_url=hosts.http, demo=demo, credentials=credentials),
      sockets={
        name: socket(f'{hosts.ws}/ws/v5/{name}', credentials=credentials)
        for name, socket in SOCKETS.items()
      },
      validate=validate,
    )

  async def __aenter__(self) -> Self:
    connections = (self.http.http, *self.sockets.values())
    await asyncio.gather(*(conn.__aenter__() for conn in connections))
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    connections = (self.http.http, *self.sockets.values())
    await asyncio.gather(
      *(conn.__aexit__(exc_type, exc_value, traceback) for conn in connections)
    )

  def parse(
    self, data: Any, response_type: type[T] | UnionType, validate: bool | None
  ) -> T:
    """Validate a payload, unless validation is off."""
    if self.validate if validate is None else validate:
      # As in `dump`, a union is a `UnionType`.
      return validator(cast(type[T], response_type)).python(data)
    else:
      return data

  async def request(
    self,
    request: object | None = None,
    *,
    method: Literal['GET', 'POST'] | None = None,
    path: str,
    meta: RpcMeta,
    request_type: type | UnionType | None = None,
    response_type: type[T],
    validate: bool | None = None,
    transport: Literal['http', 'ws'] = 'http',
  ) -> T:
    """Send one request and return the `data` of its reply. See `RpcEndpoint.request`."""
    args = dump(request, request_type)
    beside: dict[str, Any] = {}
    if (name := meta.get('args')) is not None:
      beside = args
      args = beside.pop(name)
    if method is None or transport == 'ws':
      op = path.removeprefix('/api/v5/').removeprefix('trade/').replace('/', '-')
      data = await self.sockets[meta.get('socket', 'private')].operation(
        op, args if isinstance(args, list) else [args], beside=beside
      )
    else:
      data = await self.http.request(
        method, path, args, headers=beside, public=meta.get('public', False)
      )
    return self.parse(data, response_type, validate)

  def subscribe(
    self,
    channel: str,
    parameters: object | None = None,
    *,
    meta: StreamMeta,
    request_type: type | UnionType | None = None,
    response_type: type[T] | UnionType,
    validate: bool | None = None,
  ) -> StreamManager[T, Any, Any]:
    """Subscribe to one channel. See `StreamEndpoint.subscribe`."""
    params: dict[str, Any] = dump(parameters, request_type)
    name = re.sub(r'\{(\w+)\}', lambda match: params.pop(match[1]), channel)
    arg = {'channel': name, **params}
    socket = self.sockets[meta['socket']]
    manager = socket.subscribe(
      socket.channel_key(arg), {'arg': arg, 'login': not meta.get('public', False)}
    )
    return manager.map(lambda frame: self.parse(push(frame), response_type, validate))
