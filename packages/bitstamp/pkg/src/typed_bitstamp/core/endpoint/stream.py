"""Base class for channel subscription endpoints."""

from typing_extensions import Any, NotRequired, Protocol, TypedDict, TypeVar
from dataclasses import dataclass
from types import UnionType

from typed_core.util import StreamManager

T = TypeVar('T')


class StreamMeta(TypedDict):
  """What the client needs to know about one channel."""

  public: NotRequired[bool]
  """Whether it is open to everyone. The others belong to the account of the API key."""


class StreamClient(Protocol):
  """What a transport implements to back a `StreamEndpoint`."""

  def subscribe(
    self,
    channel: str,
    *,
    meta: StreamMeta,
    response_type: type[T] | UnionType,
    validate: bool | None = None,
  ) -> StreamManager[T, Any, Any]:
    """Subscribe to one channel. See `StreamEndpoint.subscribe`."""
    ...


@dataclass(kw_only=True, frozen=True)
class StreamEndpoint:
  """Base class for channel subscription endpoints."""

  client: StreamClient

  def subscribe(
    self,
    channel: str,
    parameters: None = None,
    *,
    meta: StreamMeta,
    response_type: type[T] | UnionType,
    validate: bool | None = None,
  ) -> StreamManager[T, Any, Any]:
    """Subscribe to one channel. Nothing is sent until the result is awaited or entered.

    Args:
      channel: Channel name. A private channel goes without the `private-`
        prefix and the user ID, which the client adds.
      parameters: Unused. The generated methods of channels without parameters pass `None`.
      meta: What the client needs to know about the channel.
      response_type: Type of each pushed message.
      validate: Override the client's default validation of the messages.
    """
    return self.client.subscribe(
      channel,
      meta=meta,
      response_type=response_type,
      validate=validate,
    )
