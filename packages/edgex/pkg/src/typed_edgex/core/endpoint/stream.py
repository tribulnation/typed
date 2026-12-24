"""Base endpoint class for the WebSocket streams: one `subscribe()` call per stream method."""

from typing_extensions import Any, Literal, NotRequired, Protocol, TypedDict, TypeVar
from dataclasses import dataclass
from types import UnionType

from typed_core.util import StreamManager
from typed_core.validation import validator

T = TypeVar('T', default=Any)


class StreamMeta(TypedDict):
  """Per-stream quirks; `{}` is a public channel."""

  socket: NotRequired[Literal['private']]
  """`private` for the account stream, which has its own authenticated connection."""


class StreamClient(Protocol):
  """Structural interface the WebSocket transport implements to back a `StreamEndpoint`."""

  def subscribe(
    self,
    channel: str,
    *,
    meta: StreamMeta,
    validator: validator[T] | None = None,
    validate: bool | None = None,
  ) -> StreamManager[T, None, None]:
    """Subscribe to `channel` on the socket `meta` picks."""
    ...


@dataclass(kw_only=True, frozen=True)
class StreamEndpoint:
  """Base class for WebSocket stream endpoints."""

  client: StreamClient
  """The WebSocket transport."""

  def subscribe(
    self,
    channel: str,
    parameters: None = None,
    *,
    meta: StreamMeta,
    validate: bool | None = None,
    response_type: type[T] | UnionType | None = None,
  ) -> StreamManager[T, None, None]:
    """Subscribe to one channel.

    Args:
      channel: Channel name, e.g. `depth.30000001.15`.
      parameters: Always `None`: the channel name holds them. Generated calls pass it.
      meta: Which socket serves the channel.
      validate: Per-call override of pushed-message validation.
      response_type: The stream's message type, used to validate each push.
    """
    return self.client.subscribe(
      channel,
      meta=meta,
      validator=validator(response_type) if response_type is not None else None,  # type: ignore[arg-type]
      validate=validate,
    )
