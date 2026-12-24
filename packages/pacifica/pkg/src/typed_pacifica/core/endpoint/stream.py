"""Base endpoint class for the WebSocket subscriptions."""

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

from typed_core.util import StreamManager
from typed_core.validation import validator

from .wire import dump_request

T = TypeVar('T', default=Any)


class StreamMeta(TypedDict):
  """Per-channel facts of a subscription. Every key is optional."""

  default_account: NotRequired[bool]
  """Whether the channel follows an account: an omitted `account` is the client's own."""
  route: NotRequired[dict[str, str]]
  """The message field that repeats each of these parameters, e.g. `{'symbol': 's'}`. It
  tells apart subscriptions to one channel; a channel without it takes one at a time.
  """
  envelope: NotRequired[Literal['frame']]
  """`frame` to deliver the whole message, for a channel with fields beside `data`."""


class StreamClient(Protocol):
  """What the WebSocket transport implements to back a `StreamEndpoint`."""

  def subscribe(
    self,
    channel: str,
    params: Mapping[str, Any],
    *,
    meta: StreamMeta,
    validator: validator[T],
    validate: bool | None = None,
  ) -> StreamManager[T, Any, Any]:
    """Subscribe to `channel` (its `source` on the wire).

    Args:
      channel: Channel name.
      params: Subscription parameters.
      meta: How the channel's messages are routed and unwrapped.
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
    meta: StreamMeta,
    validate: bool | None = None,
    request_type: type[Any] | UnionType | None = None,
    response_type: type[T] | UnionType,
  ) -> StreamManager[T, Any, Any]:
    """Subscribe to one channel.

    Args:
      channel: Channel name.
      parameters: The channel's `Parameters` value, or `None`.
      meta: How the channel's messages are routed and unwrapped.
      validate: Per-call override of message validation.
      request_type: The channel's parameters type, used to serialize `parameters`.
      response_type: The channel's message type, used to validate each message.
    """
    return self.client.subscribe(
      channel,
      dump_request(parameters, request_type),
      meta=meta,
      validator=validator(response_type),  # type: ignore[type-var]
      validate=validate,
    )
