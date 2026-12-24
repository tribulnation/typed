"""Base endpoint class for the REST API: one `request()` call per endpoint method."""

from typing_extensions import Any, Literal, NotRequired, Protocol, TypedDict, TypeVar
from dataclasses import dataclass
from types import UnionType

from typed_core.validation import validator

from .wire import dump_request

T = TypeVar('T')

Method = Literal['GET', 'POST']
"""HTTP verbs the REST API uses."""

Auth = Literal['user', 'account']
"""How a private call authenticates: `user` with the API key alone, `account` also naming
the client's own account in `accountId` when the caller gives none."""

SignKind = Literal['order', 'amend', 'chase', 'margin_mode', 'transfer', 'withdrawal']
"""Which signature a call's body carries."""


class Meta(TypedDict):
  """Per-endpoint quirks of a REST call; `{}` is a public call."""

  auth: NotRequired[Auth]
  """Absent on a public call."""
  sign: NotRequired[SignKind]
  """The signature the core attaches to the body."""


class RpcClient(Protocol):
  """Structural interface the REST transport implements to back an `RpcEndpoint`."""

  async def request(
    self,
    method: Method,
    path: str,
    values: dict[str, Any],
    *,
    meta: Meta,
    validator: validator[T] | None = None,
    validate: bool | None = None,
  ) -> T:
    """Send one request, unwrap the envelope and map errors, then validate.

    Args:
      method: HTTP verb.
      path: Full URL path.
      values: The request's fields: the query string of a `GET`, the JSON body of a `POST`.
      meta: How the call authenticates and signs.
      validator: Response validator.
      validate: Per-call override of response validation.
    """
    ...


@dataclass(kw_only=True, frozen=True)
class RpcEndpoint:
  """Base class for REST endpoints."""

  client: RpcClient
  """The REST transport."""

  async def request(
    self,
    request: Any = None,
    *,
    method: Method,
    path: str,
    meta: Meta,
    validate: bool | None = None,
    request_type: type[Any] | UnionType | None = None,
    response_type: type[T] | UnionType | None = None,
  ) -> T:
    """Perform one REST call.

    Args:
      request: The endpoint's `Request` value, or `None` for a parameterless call.
      method: HTTP verb.
      path: Full URL path.
      meta: How the call authenticates and signs.
      validate: Per-call override of response validation.
      request_type: The endpoint's request type, used to serialize `request`.
      response_type: The endpoint's response type, used to validate the reply.
    """
    return await self.client.request(
      method,
      path,
      dump_request(request, request_type),
      meta=meta,
      validator=validator(response_type) if response_type is not None else None,  # type: ignore[arg-type]
      validate=validate,
    )
