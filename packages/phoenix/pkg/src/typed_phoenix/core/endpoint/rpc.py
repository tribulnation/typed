"""Base class of the REST endpoints."""

from typing_extensions import (
  Any,
  Literal,
  Mapping,
  NotRequired,
  Protocol,
  TypedDict,
  TypeVar,
)
from dataclasses import dataclass
from types import UnionType

from typed_core.validation import validator

from .wire import dump_request, fill_path

T = TypeVar('T')

Method = Literal['GET', 'POST']


class Meta(TypedDict):
  """What the client needs to know about an endpoint; `{}` for a public JSON read."""

  auth: NotRequired[Literal['session', 'logout']]
  """The call needs a login, or needs one and ends it."""
  first: NotRequired[list[str]]
  """Parameters of the first page only: Phoenix refuses them beside a `cursor`, so they are
  not sent with one."""
  file: NotRequired[bool]
  """It answers a file, returned as `bytes`."""


class RpcClient(Protocol):
  """What backs a `RpcEndpoint`."""

  async def request(
    self,
    method: Method,
    path: str,
    values: Mapping[str, Any],
    *,
    meta: Meta,
    validator: validator[T],
    validate: bool | None = None,
  ) -> T:
    """Send one request and return its checked reply.

    Args:
      method: HTTP method.
      path: Path below the base URL.
      values: Query of a `GET`, body of a `POST`.
      meta: What the client needs to know about the endpoint.
      validator: Validator of the reply.
      validate: Override the client's default validation.
    """
    ...


@dataclass(kw_only=True, frozen=True)
class RpcEndpoint:
  """Base class of the REST endpoints."""

  client: RpcClient

  async def request(
    self,
    request: Any = None,
    *,
    method: Method,
    path: str,
    meta: Meta,
    validate: bool | None = None,
    request_type: type[Any] | UnionType | None = None,
    response_type: type[T] | UnionType | None,
  ) -> T:
    """Perform one call.

    Args:
      request: Parameters, if it has any.
      method: HTTP method.
      path: Path, with `{placeholders}` filled from `request`.
      meta: What the client needs to know about the endpoint.
      validate: Override the client's default validation.
      request_type: Type of `request`.
      response_type: Type of the reply; `None` if it is empty.
    """
    values = dump_request(request, request_type)
    path = fill_path(path, values)
    if 'cursor' in values:
      for name in meta.get('first', []):
        values.pop(name, None)
    return await self.client.request(
      method,
      path,
      values,
      meta=meta,
      validator=validator(response_type),  # type: ignore[type-var]
      validate=validate,
    )
