"""Base class for request/reply endpoints."""

from typing_extensions import Literal, NotRequired, Protocol, TypedDict, TypeVar
from dataclasses import dataclass
from types import UnionType

T = TypeVar('T')


class RpcMeta(TypedDict):
  """What the client needs to know about one endpoint."""

  public: NotRequired[bool]
  """Whether it is sent without credentials."""
  json: NotRequired[bool]
  """Whether its body is JSON instead of a form."""


class RpcClient(Protocol):
  """What a transport implements to back an `RpcEndpoint`."""

  async def request(
    self,
    request: object | None = None,
    *,
    method: Literal['GET', 'POST'],
    path: str,
    meta: RpcMeta,
    request_type: type | UnionType | None = None,
    response_type: type[T] | UnionType | None,
    validate: bool | None = None,
  ) -> T:
    """Send one request and return its response. See `RpcEndpoint.request`."""
    ...


@dataclass(kw_only=True, frozen=True)
class RpcEndpoint:
  """Base class for request/reply endpoints."""

  client: RpcClient

  async def request(
    self,
    request: object | None = None,
    *,
    method: Literal['GET', 'POST'],
    path: str,
    meta: RpcMeta,
    request_type: type | UnionType | None = None,
    response_type: type[T] | UnionType | None,
    validate: bool | None = None,
  ) -> T:
    """Send one request and return its response.

    Args:
      request: Parameters. Those named in `path` go there, and the rest in the query string
        of a `GET` or the body of a `POST`.
      method: HTTP method.
      path: HTTP path, possibly with `{name}` placeholders.
      meta: What the client needs to know about the endpoint.
      request_type: Type of `request`, used to serialize it.
      response_type: Type of the response, `None` if it has no body.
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
