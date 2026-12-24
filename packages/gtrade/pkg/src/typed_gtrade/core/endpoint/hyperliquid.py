"""Base endpoint classes for the Hyperliquid-compatible API: info queries, signed exchange
actions and WebSocket subscriptions, all over one client."""

from typing_extensions import Any, Literal, Mapping, Protocol, Self, TypeVar
from dataclasses import dataclass
from types import UnionType

from typed_core.util import StreamManager
from typed_core.validation import validator

from .wire import dump_request

T = TypeVar('T', default=Any)

Transport = Literal['http', 'ws']
"""What carries an info query or an exchange action: `POST`, or the WebSocket."""


class HyperliquidClient(Protocol):
  """Structural interface the Hyperliquid-compatible API's transport implements."""

  async def info(
    self,
    query: Mapping[str, Any],
    *,
    transport: Transport,
    validator: 'validator[T] | None' = None,
    validate: bool | None = None,
  ) -> T:
    """Send one info query, map errors and validate.

    Args:
      query: The wire query, `type` included.
      transport: What carries it.
      validator: Response validator.
      validate: Per-call override of response validation.
    """
    ...

  async def exchange(
    self,
    action: Mapping[str, Any],
    *,
    expires_after: int | None,
    transport: Transport,
    validator: 'validator[T] | None' = None,
    validate: bool | None = None,
  ) -> T:
    """Sign and send one exchange action, map errors and validate.

    Args:
      action: The wire action, `type` first.
      expires_after: Epoch milliseconds after which the venue rejects it.
      transport: What carries it.
      validator: Response validator.
      validate: Per-call override of response validation.
    """
    ...

  def subscribe(
    self,
    channel: str,
    parameters: Mapping[str, Any],
    *,
    validator: 'validator[T] | None' = None,
    validate: bool | None = None,
  ) -> 'StreamManager[T, Any, Any]':
    """Subscribe to one channel, validating each message.

    Args:
      channel: The channel its messages arrive on.
      parameters: The subscription's own fields (`coin`, `user`, ...).
      validator: Message validator.
      validate: Per-call override of validation.
    """
    ...

  async def __aenter__(self) -> Self: ...

  async def __aexit__(self, exc_type, exc_value, traceback): ...


@dataclass(kw_only=True, frozen=True)
class HyperliquidEndpoint:
  """What every Hyperliquid-compatible endpoint shares: the client and its lifecycle."""

  client: HyperliquidClient

  async def __aenter__(self) -> Self:
    await self.client.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    await self.client.__aexit__(exc_type, exc_value, traceback)


@dataclass(kw_only=True, frozen=True)
class InfoEndpoint(HyperliquidEndpoint):
  """Base class for info queries."""

  async def request(
    self,
    request: Any = None,
    *,
    method: Literal['POST'],
    path: str,
    validate: bool | None = None,
    transport: Transport,
    request_type: type[Any] | UnionType | None = None,
    response_type: type[T] | UnionType | None = None,
  ) -> T:
    """Send one info query, `{"type": path, ...fields}` (`candleSnapshot` alone nests its
    fields under `req`).

    Args:
      request: The endpoint's `Request` value, or `None` for a parameterless query.
      method: Always `POST`.
      path: The query's `type`.
      validate: Per-call override of response validation.
      transport: What carries the query.
      request_type: The endpoint's request type, used to serialize `request`.
      response_type: The endpoint's response type, used to validate the reply.
    """
    values = dump_request(request, request_type)
    fields = {'req': values} if path == 'candleSnapshot' else values
    response_validator = validator(response_type) if response_type is not None else None  # type: ignore[type-var]
    return await self.client.info(
      {'type': path, **fields},
      transport=transport,
      validator=response_validator,
      validate=validate,
    )


@dataclass(kw_only=True, frozen=True)
class ExchangeEndpoint(HyperliquidEndpoint):
  """Base class for signed exchange actions."""

  async def request(
    self,
    request: Any = None,
    *,
    method: Literal['POST'],
    path: str,
    validate: bool | None = None,
    transport: Transport,
    request_type: type[Any] | UnionType | None = None,
    response_type: type[T] | UnionType | None = None,
  ) -> T:
    """Sign and send one action, `{"type": path, ...fields}`; `expiresAfter` goes beside
    the action, not in it.

    Args:
      request: The endpoint's `Request` value, or `None` for a parameterless action.
      method: Always `POST`.
      path: The action's `type`.
      validate: Per-call override of response validation.
      transport: What carries the action.
      request_type: The endpoint's request type, used to serialize `request`.
      response_type: The endpoint's response type, used to validate the reply.
    """
    values = dump_request(request, request_type)
    expires_after = values.pop('expiresAfter', None)
    response_validator = validator(response_type) if response_type is not None else None  # type: ignore[type-var]
    return await self.client.exchange(
      {'type': path, **values},
      expires_after=expires_after,
      transport=transport,
      validator=response_validator,
      validate=validate,
    )


@dataclass(kw_only=True, frozen=True)
class HyperliquidStreamEndpoint(HyperliquidEndpoint):
  """Base class for WebSocket subscriptions."""

  def subscribe(
    self,
    channel: str,
    parameters: Any = None,
    *,
    validate: bool | None = None,
    request_type: type[Any] | UnionType | None = None,
    response_type: type[T] | UnionType | None = None,
  ) -> 'StreamManager[T, Any, Any]':
    """Subscribe to one channel; each item is a message's `data`.

    Args:
      channel: The channel its messages arrive on.
      parameters: The generated parameters value, or `None`.
      validate: Per-call override of message validation.
      request_type: The generated parameters type, used to serialize `parameters`.
      response_type: The generated message type, used to validate each message.
    """
    message_validator = validator(response_type) if response_type is not None else None  # type: ignore[type-var]
    return self.client.subscribe(
      channel,
      dump_request(parameters, request_type),
      validator=message_validator,
      validate=validate,
    )
