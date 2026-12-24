"""Base class for request/reply endpoints."""

from typing_extensions import Literal, NotRequired, Protocol, TypedDict, TypeVar
from dataclasses import dataclass
from types import UnionType

T = TypeVar('T')

Method = Literal['GET', 'POST', 'PUT', 'DELETE']


class RpcMeta(TypedDict):
  """What the client needs to know about one endpoint."""

  public: NotRequired[bool]
  """Whether it is sent without credentials."""
  json: NotRequired[bool]
  """Whether its parameters go in a JSON body instead of the query string."""
  signed_in_query: NotRequired[bool]
  """Whether the timestamp and the signature of a `json` call stay in the query string."""
  file: NotRequired[bool]
  """Whether it answers a file, returned as `bytes`."""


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
    response_type: type[T] | UnionType,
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
    response_type: type[T] | UnionType,
    validate: bool | None = None,
  ) -> T:
    """Send one request and return the `data` of its response.

    Args:
      request: Parameters.
      method: HTTP method.
      path: HTTP path.
      meta: What the client needs to know about the endpoint.
      request_type: Type of `request`, used to serialize it.
      response_type: Type of the response's `data`.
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
