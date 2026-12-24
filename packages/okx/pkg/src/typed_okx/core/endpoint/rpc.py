"""Base class for request/reply endpoints."""

from typing_extensions import Literal, NotRequired, Protocol, TypedDict, TypeVar
from dataclasses import dataclass
from types import UnionType

T = TypeVar('T')


class RpcMeta(TypedDict):
  """What the client needs to know about one endpoint."""

  public: NotRequired[bool]
  """Whether it is sent without credentials."""
  args: NotRequired[str]
  """The parameter that holds the arguments, when others such as `expTime` go beside them: as
  headers over HTTP, and as fields of the frame over WebSocket."""
  socket: NotRequired[Literal['private', 'business', 'trade-sbe']]
  """WebSocket path that serves the operation; `private` when omitted."""


class RpcClient(Protocol):
  """What a transport implements to back an `RpcEndpoint`."""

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
  ) -> T: ...


@dataclass(kw_only=True, frozen=True)
class RpcEndpoint:
  """Base class for request/reply endpoints."""

  client: RpcClient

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
    """Send one request and return the `data` of its reply.

    Args:
      request: Parameters, sent as the query string of a `GET`, the JSON body of a `POST`, or
        the arguments of a WebSocket operation.
      method: HTTP method; `None` for an operation that only exists over WebSocket.
      path: HTTP path, or the name of the WebSocket operation. An operation that exists on
        both transports is named after its path: `/api/v5/sprd/order` is `sprd-order`, and
        `/api/v5/trade/mass-cancel` is `mass-cancel`, without `trade`. An SBE operation has the
        name of its message, such as `PlaceOrder`.
      meta: What the client needs to know about the endpoint.
      request_type: Type of `request`, used to serialize it.
      response_type: Type of the reply's `data`.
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
