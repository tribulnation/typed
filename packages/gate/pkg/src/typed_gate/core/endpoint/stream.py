"""Base class for channel subscription endpoints."""

from typing_extensions import Any, NotRequired, Protocol, TypedDict, TypeVar
from dataclasses import dataclass
from types import UnionType

from typed_core.util import StreamManager

T = TypeVar('T')


class Match(TypedDict):
  """How to tell the pushes of one subscription from those of the same channel."""

  field: str
  """Field of the pushed `result`, or of its items, that names what was subscribed to."""
  values: list[str]
  """What it holds, such as `{contracts}` or `{interval}_{contract}`, where a parameter that is a
  list stands for each of its items. With `!all`, everything in the channel."""


class StreamMeta(TypedDict):
  """What the client needs to know about one channel."""

  socket: str
  """WebSocket that serves it, such as `futures/{settle}`."""
  public: NotRequired[bool]
  """Whether it needs no credentials."""
  payload: NotRequired[list[str]]
  """The items of the payload, such as `{interval}` or `ob.{contract}.{level}`, when it is a list.
  A parameter that is a list adds one for each of its items, and one that is not given adds
  none. When omitted, the payload is the object of parameters."""
  match: NotRequired[Match]
  """When omitted, the connection has a single subscription to the channel."""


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
      parameters: Parameters of the subscription.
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
