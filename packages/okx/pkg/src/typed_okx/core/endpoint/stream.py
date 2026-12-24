"""Base class for channel subscription endpoints."""

from typing_extensions import (
  Any,
  Literal,
  NotRequired,
  Protocol,
  TypedDict,
  TypeVar,
)
from dataclasses import dataclass
from types import UnionType

from typed_core.util import StreamManager

T = TypeVar('T')

SocketName = Literal[
  'public', 'private', 'business', 'public-sbe', 'trade-sbe', 'private-sbe'
]
"""The WebSocket paths OKX splits its channels and operations over."""


class StreamMeta(TypedDict):
  """What the client needs to know about one channel."""

  socket: SocketName
  """The path that serves it."""
  public: NotRequired[bool]
  """Whether it needs no login. The private and SBE paths always need one, and the other
  two serve both kinds of channels."""


class StreamClient(Protocol):
  """What a transport implements to back a `StreamEndpoint`."""

  def subscribe(
    self,
    channel: str,
    parameters: object | None = None,
    *,
    meta: StreamMeta,
    request_type: type | UnionType | None = None,
    response_type: type[T] | UnionType,
    validate: bool | None = None,
  ) -> StreamManager[T, Any, Any]: ...


@dataclass(kw_only=True, frozen=True)
class StreamEndpoint:
  """Base class for channel subscription endpoints."""

  client: StreamClient

  def subscribe(
    self,
    channel: str,
    parameters: object | None = None,
    *,
    meta: StreamMeta,
    request_type: type | UnionType | None = None,
    response_type: type[T] | UnionType,
    validate: bool | None = None,
  ) -> StreamManager[T, Any, Any]:
    """Subscribe to one channel. Nothing is sent until the result is awaited or entered.

    Args:
      channel: Channel name. `{name}` placeholders are filled from `parameters`.
      parameters: The remaining fields of the subscription argument.
      meta: What the client needs to know about the channel.
      request_type: Type of `parameters`, used to serialize them.
      response_type: Type of each pushed message.
      validate: Override the client's default validation of the messages.
    """
    return self.client.subscribe(
      channel,
      parameters,
      meta=meta,
      request_type=request_type,
      response_type=response_type,
      validate=validate,
    )
