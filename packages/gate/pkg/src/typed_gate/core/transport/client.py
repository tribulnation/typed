"""The transport behind every endpoint: one HTTP host and several WebSockets."""

from typing_extensions import Any, Literal, Mapping, Self, TypeVar, cast
from dataclasses import dataclass
from types import UnionType
from urllib.parse import quote
import asyncio
import re

import orjson
import pydantic

from typed_core.exceptions import BadRequest, LogicError
from typed_core.util import StreamManager
from typed_core.validation import validator

from ..auth import Credentials
from ..endpoint.rpc import Method, RpcClient, RpcMeta
from ..endpoint.stream import StreamClient, StreamMeta
from ..hosts import Hosts
from .crossex import CrossexSocket
from .http import SIZE_HEADER, HttpTransport, query_value
from .ws import GateSocket

T = TypeVar('T')

PLACEHOLDER = re.compile(r'\{(\w+)\}')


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


def take(template: str, params: dict[str, Any]) -> str:
  """Fill the placeholders of `template` with parameters, and remove those from `params`.

  Raises:
    BadRequest: A parameter would change which path is called. Nothing was sent.
  """

  def fill(match: re.Match[str]) -> str:
    value = str(params.pop(match[1]))
    # `DELETE /spot/orders/` with an empty id, `.` or `..` could cancel every order.
    if value.strip() in ('', '.', '..'):
      raise BadRequest(f'Invalid request, not sent: {match[1]} cannot be {value!r}')
    return quote(value, safe='')

  return PLACEHOLDER.sub(fill, template)


def is_header(name: str) -> bool:
  """Whether a parameter is sent as a header."""
  return name.lower().startswith('x-') or name == 'timeUnit'


def take_headers(params: dict[str, Any]) -> dict[str, str]:
  """Remove the headers from `params` and return them."""
  return {name: str(params.pop(name)) for name in list(params) if is_header(name)}


def split(
  method: Method, params: dict[str, Any], meta: RpcMeta
) -> tuple[dict[str, Any], Any]:
  """Divide parameters between the query string and the body. See `RpcMeta`."""
  if (name := meta.get('body')) is not None:
    body = params.pop(name)
    return params, body
  names = meta.get('query', list(params) if method in ('GET', 'DELETE') else [])
  query = {name: params.pop(name) for name in names if name in params}
  return query, params or None


def expand(templates: list[str], params: Mapping[str, Any]) -> list[str]:
  """Every value that the templates stand for. A list stands for each of its items, and a
  template whose parameter was not given for none."""
  expanded = []
  for template in templates:
    values = [template]
    for name in PLACEHOLDER.findall(template):
      given = params.get(name, [])
      items = given if isinstance(given, list) else [given]
      values = [v.replace(f'{{{name}}}', query_value(x)) for v in values for x in items]
    expanded += values
  return expanded


@dataclass(kw_only=True)
class GateClient(RpcClient, StreamClient):
  """Sends requests over HTTP or WebSocket, and subscribes to channels.

  Every connection opens on first use, so an unused one costs nothing.
  """

  http: HttpTransport
  sockets: Mapping[str, GateSocket]
  validate: bool = True
  """Whether to validate responses, unless a call says otherwise."""

  @classmethod
  def new(
    cls, hosts: Hosts, *, credentials: Credentials | None, validate: bool
  ) -> Self:
    """Build the transport for one environment.

    Args:
      hosts: Hosts of the environment.
      credentials: API key, or `None` for public data only.
      validate: Whether to validate responses by default.
    """
    return cls(
      http=HttpTransport(base_url=hosts.http, credentials=credentials),
      sockets={
        name: (CrossexSocket if name == 'crossex' else GateSocket)(
          url, credentials=credentials, headers=SIZE_HEADER
        )
        for name, url in hosts.sockets.items()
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

  def socket(self, name: str) -> GateSocket:
    """The WebSocket called `name`.

    Raises:
      LogicError: The environment has none, as the testnet for some products.
    """
    if name not in self.sockets:
      raise LogicError(f'There is no {name!r} WebSocket in this environment')
    return self.sockets[name]

  def parse(
    self, data: Any, response_type: type[T] | UnionType | None, validate: bool | None
  ) -> T:
    """Validate a payload, unless validation is off. Without a type, there is no result."""
    if response_type is None:
      data = None
    if self.validate if validate is None else validate:
      # As in `dump`, a union is a `UnionType`.
      return validator(cast(type[T], response_type)).python(data)
    else:
      return data

  async def request(
    self,
    request: object | None = None,
    *,
    method: Method | None = None,
    path: str,
    meta: RpcMeta,
    request_type: type | UnionType | None = None,
    response_type: type[T] | UnionType | None,
    validate: bool | None = None,
    transport: Literal['http', 'ws'] = 'http',
  ) -> T:
    """Send one request and return its result. See `RpcEndpoint.request`."""
    params: dict[str, Any] = dump(request, request_type)
    headers = take_headers(params)
    if method is None or transport == 'ws':
      socket = self.socket(take(meta.get('socket', ''), params))
      args = params[meta['body']] if 'body' in meta else params
      data = await socket.operation(meta.get('operation', path), args, headers=headers)
    else:
      path = take(path, params)
      query, body = split(method, params, meta)
      data = await self.http.request(
        method,
        path,
        query=query,
        body=body,
        headers=headers,
        public=meta.get('public', False),
        envelope=meta.get('envelope', False),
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
    match = meta.get('match')
    values = expand(match['values'], params) if match is not None else []
    if any('!all' in value for value in values):
      values = []
    socket = self.socket(take(meta['socket'], params))
    channel = take(channel, params)
    if (templates := meta.get('payload')) is not None:
      payload = expand(templates, params)
    else:
      payload = params or None
    manager = socket.subscribe(
      f'{channel} {orjson.dumps(payload).decode()}',
      {
        'channel': channel,
        'payload': payload,
        'private': not meta.get('public', False),
        'field': match['field'] if match is not None else None,
        'values': values,
      },
    )
    return manager.map(lambda frame: self.parse(frame, response_type, validate))
