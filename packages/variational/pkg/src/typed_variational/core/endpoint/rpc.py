"""Base endpoint class: one `request()` call per endpoint method."""

from typing_extensions import Any, Literal, Mapping, Protocol, TypeVar
from dataclasses import dataclass
from types import UnionType

from typed_core.validation import validator

from .wire import dump_request, fill_path

T = TypeVar('T')

Method = Literal['GET', 'POST', 'DELETE']
"""HTTP verbs the API uses."""


class RpcClient(Protocol):
  """What a transport implements to back an `RpcEndpoint`."""

  async def request(
    self,
    method: Method,
    path: str,
    values: Mapping[str, Any],
    *,
    validator: validator[T],
    validate: bool | None = None,
  ) -> T:
    """Send one request, map errors and validate the reply.

    Args:
      method: HTTP verb.
      path: URL path, placeholders already filled.
      values: The JSON body of a `POST`, or the query parameters of any other verb.
      validator: Response validator.
      validate: Per-call override of response validation.
    """
    ...


@dataclass(kw_only=True, frozen=True)
class RpcEndpoint:
  """Base class for endpoints."""

  client: RpcClient
  """The transport."""

  async def request(
    self,
    request: Any = None,
    *,
    method: Method,
    path: str,
    validate: bool | None = None,
    request_type: type[Any] | UnionType | None = None,
    response_type: type[T] | UnionType,
  ) -> T:
    """Perform one call.

    Args:
      request: The endpoint's `Request` value, or `None` for a parameterless call.
      method: HTTP verb.
      path: URL path, possibly with `{placeholders}` filled from `request`.
      validate: Per-call override of response validation.
      request_type: The endpoint's request type, used to serialize `request`.
      response_type: The endpoint's response type, used to validate the reply.
    """
    values = dump_request(request, request_type)
    return await self.client.request(
      method,
      fill_path(path, values),
      values,
      validator=validator(response_type),  # type: ignore[type-var]
      validate=validate,
    )
