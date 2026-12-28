"""The transport behind every endpoint: one HTTP host and one WebSocket."""

from typing_extensions import Any, Self, TypeVar, cast
from dataclasses import dataclass
from types import UnionType
import re

import pydantic

from typed_core.exceptions import BadRequest
from typed_core.util import StreamManager
from typed_core.validation import validator

from ..auth import Credentials
from ..endpoint.rpc import Method, RpcClient, RpcMeta
from ..endpoint.stream import StreamClient, StreamMeta
from ..regions import HTTP_HOSTS, WS_HOST, Region
from .http import HttpTransport
from .ws import BackpackSocket

T = TypeVar('T')


def dump(request: object | None, request_type: type | UnionType | None) -> Any:
  """Convert a request to JSON values through its declared type. Without one, no parameters.

  Raises:
    BadRequest: The request does not match its type. Nothing was sent.
  """
  if request is None:
    return {}
  # A union of request types is a `UnionType`, which `validator` accepts but does not declare.
  declared = validator(cast(type, request_type)).adapter
  try:
    # Serializing alone would drop a misspelled field, such as a stop loss.
    return declared.dump_python(
      declared.validate_python(request, extra='forbid'), mode='json'
    )
  except pydantic.ValidationError as error:
    problem = '; '.join(
      f'{".".join(map(str, e["loc"]))}: {e["msg"]}'
      for e in error.errors(include_input=False, include_url=False)
    )
  # Raised out here, without the original error, which quotes the input: that can hold
  # addresses and two-factor codes.
  raise BadRequest(f'Invalid request, not sent: {problem}')


def stream_name(channel: str, params: dict[str, str]) -> str:
  """Fill the `.{name}` parts of a stream name, leaving out those without a value."""
  return re.sub(
    r'\.\{(\w+)\}',
    lambda part: f'.{params[part[1]]}' if part[1] in params else '',
    channel,
  )


@dataclass(kw_only=True)
class BackpackClient(RpcClient, StreamClient):
  """Sends requests over HTTP and subscribes to streams over the WebSocket.

  Each connection opens on first use, so an unused one costs nothing.
  """

  http: HttpTransport
  socket: BackpackSocket
  validate: bool
  """Whether to validate responses, unless a call says otherwise."""

  @classmethod
  def new(
    cls, *, region: Region, credentials: Credentials | None, validate: bool
  ) -> Self:
    """Build the transport for one region.

    Args:
      region: Region where the account was registered.
      credentials: API key, or `None` for public data only.
      validate: Whether to validate responses by default.
    """
    return cls(
      http=HttpTransport(base_url=HTTP_HOSTS[region], credentials=credentials),
      socket=BackpackSocket(WS_HOST, credentials=credentials),
      validate=validate,
    )

  async def __aenter__(self) -> Self:
    await self.http.http.__aenter__()
    await self.socket.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    try:
      await self.socket.__aexit__(exc_type, exc_value, traceback)
    finally:
      await self.http.http.__aexit__(exc_type, exc_value, traceback)

  def parse(
    self, data: Any, response_type: type[T] | object, validate: bool | None
  ) -> T:
    """Validate a payload, unless validation is off."""
    if self.validate if validate is None else validate:
      # `validator` also accepts what is not a `type`, but does not declare it.
      return validator(cast(type[T], response_type)).python(data)
    else:
      return data

  async def request(
    self,
    request: object | None = None,
    *,
    method: Method,
    path: str,
    meta: RpcMeta,
    request_type: type | UnionType | None = None,
    response_type: type[T] | object,
    validate: bool | None = None,
  ) -> T:
    """Send one request and return its response. See `RpcEndpoint.request`."""
    data = await self.http.request(
      method, path, dump(request, request_type), instruction=meta.get('instruction')
    )
    return self.parse(data, response_type, validate)

  def subscribe(
    self,
    channel: str,
    parameters: object | None = None,
    *,
    meta: StreamMeta,
    request_type: type | UnionType | None = None,
    response_type: type[T] | object,
    validate: bool | None = None,
  ) -> StreamManager[T, Any, Any]:
    """Subscribe to one stream. See `StreamEndpoint.subscribe`."""
    name = stream_name(channel, dump(parameters, request_type))
    manager = self.socket.subscribe(name, meta.get('private'))
    return manager.map(lambda data: self.parse(data, response_type, validate))
