"""Base endpoint class for the WebSocket channels."""

from typing_extensions import Any, Mapping, Protocol, TypeVar
from dataclasses import dataclass
from types import UnionType

from typed_core.util import StreamManager
from typed_core.validation import validator

from .wire import dump_request

T = TypeVar('T', default=Any)


class StreamClient(Protocol):
  """What the WebSocket transport implements to back a `StreamEndpoint`."""

  def subscribe(
    self,
    channel: str,
    params: Mapping[str, Any],
    *,
    validator: validator[T],
    validate: bool | None = None,
  ) -> StreamManager[T, Any, Any]:
    """Subscribe to `channel`.

    Args:
      channel: Channel name.
      params: Subscription parameters.
      validator: Message validator.
      validate: Per-call override of message validation.
    """
    ...


@dataclass(frozen=True, kw_only=True)
class StreamEndpoint:
  """Base class for WebSocket channels."""

  client: StreamClient
  """The WebSocket streams transport."""

  def subscribe(
    self,
    channel: str,
    parameters: Any = None,
    *,
    validate: bool | None = None,
    request_type: type[Any] | UnionType | None = None,
    response_type: type[T] | UnionType,
  ) -> StreamManager[T, Any, Any]:
    """Subscribe to one channel.

    Args:
      channel: Channel name.
      parameters: The channel's `Parameters` value, or `None`.
      validate: Per-call override of message validation.
      request_type: The channel's parameters type, used to serialize `parameters`.
      response_type: The channel's message type, used to validate each message.
    """
    return self.client.subscribe(
      channel,
      dump_request(parameters, request_type),
      # `validator` is typed for a class, but a union validates the same way.
      validator=validator(response_type),  # type: ignore[type-var]
      validate=validate,
    )
