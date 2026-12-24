"""Base endpoint classes for request/reply calls: the REST API, and the trading
operations of the WebSocket.
"""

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
"""HTTP verbs the REST API uses."""

Transport = Literal['http', 'ws']
"""How a call is sent, for the operations REST and the WebSocket share."""


class Meta(TypedDict):
  """Per-endpoint facts of a REST call. Every key is optional; `{}` is a public call."""

  default_account: NotRequired[bool]
  """Whether the call reads an account: an omitted `account` is the client's own."""
  sign: NotRequired[str]
  """The operation type a signed call is signed as, e.g. `create_order`; it is also the
  operation's name over the WebSocket. `batch_orders` signs each of its `actions` instead,
  and `subaccount` signs with both accounts' keys.
  """
  unsigned: NotRequired[list[str]]
  """Fields a signed call sends outside its signature, such as a two-factor proof."""
  envelope: NotRequired[Literal['frame']]
  """`frame` to return the whole envelope, for a call with fields beside `data`."""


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
      path: URL path below `/api/v1`, placeholders already filled.
      values: Query parameters of a `GET`, body fields of a `POST`.
      meta: How the call is authenticated and unwrapped.
      validator: Response validator.
      validate: Per-call override of response validation.
    """
    ...

  async def send(
    self,
    operation: str,
    values: Mapping[str, Any],
    *,
    validator: validator[T],
    validate: bool | None = None,
  ) -> T:
    """Sign and send one trading operation over the WebSocket, and return its reply's `data`.

    Args:
      operation: Operation name, e.g. `create_order`: also what it is signed as.
      values: The operation's fields.
      validator: Response validator.
      validate: Per-call override of response validation.
    """
    ...


@dataclass(kw_only=True, frozen=True)
class RpcEndpoint:
  """Base class for REST endpoints, some of which can also go over the WebSocket."""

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
    transport: Transport = 'http',
    request_type: type[Any] | UnionType | None = None,
    response_type: type[T] | UnionType,
  ) -> T:
    """Perform one call.

    Args:
      request: The endpoint's `Request` value, or `None` for a parameterless call.
      method: HTTP verb.
      path: URL path, possibly with `{placeholders}` filled from `request`.
      meta: How the call is authenticated and unwrapped.
      validate: Per-call override of response validation.
      transport: Send it over REST or over the WebSocket.
      request_type: The endpoint's request type, used to serialize `request`.
      response_type: The endpoint's response type, used to validate the reply.
    """
    values = dump_request(request, request_type)
    response_validator = validator(response_type)  # type: ignore[type-var]
    if transport == 'ws':
      assert 'sign' in meta, 'Only signed operations go over the WebSocket'
      return await self.client.send(
        meta['sign'], values, validator=response_validator, validate=validate
      )
    else:
      return await self.client.request(
        method,
        fill_path(path, values),
        values,
        meta=meta,
        validator=response_validator,
        validate=validate,
      )


@dataclass(kw_only=True, frozen=True)
class TradingEndpoint:
  """Base class for WebSocket trading operations whose reply differs from the REST one."""

  client: RpcClient
  """The API client."""

  async def request(
    self,
    request: Any,
    *,
    path: str,
    validate: bool | None = None,
    request_type: type[Any] | UnionType | None = None,
    response_type: type[T] | UnionType,
  ) -> T:
    """Perform one trading operation.

    Args:
      request: The operation's `Request` value.
      path: Operation name, e.g. `create_order`.
      validate: Per-call override of response validation.
      request_type: The operation's request type, used to serialize `request`.
      response_type: The operation's response type, used to validate the reply.
    """
    return await self.client.send(
      path,
      dump_request(request, request_type),
      validator=validator(response_type),  # type: ignore[type-var]
      validate=validate,
    )
