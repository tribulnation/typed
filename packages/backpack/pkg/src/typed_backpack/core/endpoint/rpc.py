"""Base class for request/reply endpoints."""

from typing_extensions import Literal, NotRequired, Protocol, TypedDict, TypeVar
from dataclasses import dataclass
from types import UnionType

T = TypeVar('T')

Method = Literal['GET', 'POST', 'PATCH', 'DELETE']


class RpcMeta(TypedDict):
  """What the client needs to know about one endpoint."""

  instruction: NotRequired[str]
  """Backpack's name for the operation, which is signed. Public endpoints have none."""


class RpcClient(Protocol):
  """What a transport implements to back an `RpcEndpoint`."""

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
  ) -> T: ...


@dataclass(kw_only=True, frozen=True)
class RpcEndpoint:
  """Base class for request/reply endpoints."""

  client: RpcClient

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
    """Send one request and return its response.

    Args:
      request: Parameters, sent as the query string of a `GET` and as a JSON body otherwise.
      method: HTTP method.
      path: Request path.
      meta: What the client needs to know about the endpoint.
      request_type: Type of `request`, used to serialize it.
      response_type: Type of the response. A union, an `Annotated` or `None` is not a `type`,
        but works too.
      validate: Override the client's default validation of the response.
    """
    return await self.client.request(
      request,
      method=method,
      path=path,
      meta=meta,
      request_type=request_type,
      response_type=response_type,
      validate=validate,
    )
