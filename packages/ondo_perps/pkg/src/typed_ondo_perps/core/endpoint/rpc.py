"""Base endpoint class for the REST calls."""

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

from ..exc import BadRequest
from .wire import dump_request, fill_path

T = TypeVar('T')

Method = Literal['GET', 'POST', 'PUT', 'PATCH', 'DELETE']
"""HTTP verbs the REST API uses."""


class Meta(TypedDict):
  """Per-endpoint facts of a REST call. Every key is optional; `{}` is signed with the API key."""

  auth: NotRequired[Literal['optional', 'token']]
  """`optional` for a public call, signed only if the client has an API key: some answer with
  the account's own fees and access then. `token` for a call that refuses API keys.
  """
  envelope: NotRequired[Literal['frame', 'empty']]
  """`frame` to return the whole envelope, for a call with a `pageInfo` beside its `result`.
  `empty` to return `None` for an empty `result`, for a call that may return nothing.
  """
  body: NotRequired[Literal[True]]
  """For a `DELETE` that sends its fields as a body, not in the query."""


class RpcClient(Protocol):
  """What the API client implements to back request/reply endpoints."""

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
    """Send one request, unwrap the envelope, map errors and validate.

    Args:
      method: HTTP verb.
      path: URL path, placeholders already filled.
      values: Query parameters of a `GET` or `DELETE`, body fields of the rest.
      meta: How the call is authenticated, sent and unwrapped.
      validator: Response validator.
      validate: Per-call override of response validation.
    """
    ...


@dataclass(kw_only=True, frozen=True)
class RpcEndpoint:
  """Base class for REST endpoints."""

  client: RpcClient
  """The API client."""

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
      request: The endpoint's `Request` value, or `None` for a parameterless call.
      method: HTTP verb.
      path: URL path, possibly with `{placeholders}` filled from `request`.
      meta: How the call is authenticated, sent and unwrapped.
      validate: Per-call override of response validation.
      request_type: The endpoint's request type, used to serialize `request`.
      response_type: The endpoint's response type, used to validate the reply; `None` if it
        returns nothing.

    Raises:
      BadRequest: The request is invalid. Nothing was sent.
    """
    values = dump_request(request, request_type)
    path = fill_path(path, values)
    if method == 'DELETE' and '' in values.values():
      # Cancelling the orders of the market `''` could cancel those of every market.
      raise BadRequest(f'Invalid request, not sent: empty value in {values}')
    return await self.client.request(
      method,
      path,
      values,
      meta=meta,
      # `validator` is typed for a class, but a union validates the same way.
      validator=validator(response_type),  # type: ignore[type-var]
      validate=validate,
    )
