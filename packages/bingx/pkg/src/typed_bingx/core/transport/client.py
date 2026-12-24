"""The transport behind every endpoint: HTTP and the WebSockets of each product."""

from typing_extensions import Any, Mapping, Self, TypeVar, cast
from dataclasses import dataclass
from types import UnionType
import asyncio
import json

import pydantic

from typed_core.exceptions import AuthError, BadRequest
from typed_core.util import StreamManager
from typed_core.validation import validator

from ..auth import Credentials
from ..endpoint.rpc import Method, RpcClient, RpcMeta
from ..endpoint.stream import Product, StreamClient, StreamMeta
from ..hosts import DEMO, LIVE
from .http import HttpTransport
from .ws import PrivateSocket, PublicSocket

T = TypeVar('T')


def dump(
  request: object | None, request_type: type | UnionType | None
) -> dict[str, Any]:
  """Serialize a request to JSON values through its declared type.

  Raises:
    BadRequest: The request does not match its type. Nothing was sent.
  """
  if request is None:
    return {}
  # A union of request types is a `UnionType`, which `validator` accepts but does not declare.
  adapter = validator(cast(type, request_type or type(request))).adapter
  try:
    # Generated types ignore unknown keys, and a misspelled one must not be lost.
    valid = adapter.validate_python(request, extra='forbid', context='request')
    return adapter.dump_python(valid, mode='json', warnings='error')
  except pydantic.ValidationError as e:
    problem = '; '.join(
      f'{".".join(map(str, error["loc"]))}: {error["msg"]}'
      for error in e.errors(include_input=False, include_url=False)
    )
  except ValueError:
    problem = 'a value cannot be written as JSON'
  # Raised out here so that it does not carry the original error, which quotes the request.
  raise BadRequest(f'Invalid request, not sent: {problem}')


@dataclass(kw_only=True)
class BingXClient(RpcClient, StreamClient):
  """Sends requests over HTTP and subscribes to channels.

  Every connection opens on first use, so an unused one costs nothing.
  """

  http: HttpTransport
  public: Mapping[Product, PublicSocket]
  private: Mapping[Product, PrivateSocket]
  validate: bool = True
  """Whether to validate responses, unless a call says otherwise."""

  @classmethod
  def new(cls, *, credentials: Credentials | None, demo: bool, validate: bool) -> Self:
    """Build the transport.

    Args:
      credentials: API key, or `None` for public data only.
      demo: Use demo trading, for the products that have it.
      validate: Whether to validate responses by default.
    """
    hosts = DEMO if demo else LIVE
    http = HttpTransport(hosts=hosts, demo=demo, credentials=credentials)
    return cls(
      http=http,
      public={product: PublicSocket(url) for product, url in hosts.ws.items()},
      private={
        product: PrivateSocket(url, http=http, subscribes=product == 'spot')
        for product, url in hosts.ws.items()
      },
      validate=validate,
    )

  async def __aenter__(self) -> Self:
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    connections = (*self.public.values(), *self.private.values(), self.http.http)
    await asyncio.gather(
      *(conn.__aexit__(exc_type, exc_value, traceback) for conn in connections)
    )

  def parse(
    self, data: Any, response_type: type[T] | UnionType, validate: bool | None
  ) -> T:
    """Validate a payload, unless validation is off."""
    if self.validate if validate is None else validate:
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
    response_type: type[T] | UnionType,
    validate: bool | None = None,
  ) -> T:
    """Send one request and return the `data` of its response. See `RpcEndpoint.request`."""
    data = await self.http.request(
      method,
      path,
      params=dump(request, request_type),
      meta=meta,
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
    """Subscribe to one channel. See `StreamEndpoint.subscribe`.

    Raises:
      AuthError: The channel is private and demo trading does not have its product.
    """
    product = meta['product']
    private = meta.get('private', False)
    if private and self.http.demo and product != 'swap':
      raise AuthError('Demo trading only covers USDT-M perpetuals.')
    socket = (self.private if private else self.public)[product]
    manager = socket.subscribe(channel.format(**dump(parameters, request_type)))
    return manager.map(lambda frame: self.parse(frame, response_type, validate))
