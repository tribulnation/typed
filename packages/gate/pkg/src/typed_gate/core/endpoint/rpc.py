"""Base class for request/reply endpoints."""

from typing_extensions import Literal, NotRequired, Protocol, TypedDict, TypeVar
from dataclasses import dataclass
from types import UnionType

T = TypeVar('T')

Method = Literal['GET', 'POST', 'PUT', 'PATCH', 'DELETE']


class RpcMeta(TypedDict):
  """What the client needs to know about one endpoint."""

  public: NotRequired[bool]
  """Whether it is sent without credentials."""
  query: NotRequired[list[str]]
  """The parameters that go in the query string, with the rest in the body. When omitted, all
  go in the query string of a `GET` or `DELETE`, and in the body of the other methods."""
  body: NotRequired[str]
  """The parameter that is the whole body, such as a list of orders. The rest go in the query
  string."""
  envelope: NotRequired[bool]
  """Whether the HTTP reply wraps its result in an object with `data`."""
  socket: NotRequired[str]
  """WebSocket that serves the operation, such as `futures/{settle}`."""
  operation: NotRequired[str]
  """Name of the operation over WebSocket, such as `futures.order_place`."""


class RpcClient(Protocol):
  """What a transport implements to back an `RpcEndpoint`."""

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
  ) -> T: ...


@dataclass(kw_only=True, frozen=True)
class RpcEndpoint:
  """Base class for request/reply endpoints."""

  client: RpcClient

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
    """Send one request and return its result.

    Args:
      request: Parameters. Those named in `path` go there, and headers such as
        `x-gate-exptime` go as headers.
      method: HTTP method; `None` for an operation that only exists over WebSocket.
      path: HTTP path after `/api/v4`, with `{name}` placeholders, or the name of an
        operation that only exists over WebSocket.
      meta: What the client needs to know about the endpoint.
      request_type: Type of `request`, used to serialize it.
      response_type: Type of the result; `None` ignores it.
      validate: Override the client's default validation of the response.
      transport: Transport to use.
    """
    return await self.client.request(
      request,
      method=method,
      path=path,
      meta=meta,
      request_type=request_type,
      response_type=response_type,
      validate=validate,
      transport=transport,
    )
