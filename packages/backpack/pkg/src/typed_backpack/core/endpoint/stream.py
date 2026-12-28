"""Base class for stream endpoints."""

from typing_extensions import Any, NotRequired, Protocol, TypedDict, TypeVar
from dataclasses import dataclass
from types import UnionType

from typed_core.util import StreamManager

T = TypeVar('T')


class StreamMeta(TypedDict):
  """What the client needs to know about one stream."""

  private: NotRequired[bool]
  """Whether subscribing to it is signed."""


class StreamClient(Protocol):
  """What a transport implements to back a `StreamEndpoint`."""

  def subscribe(
    self,
    channel: str,
    parameters: object | None = None,
    *,
    meta: StreamMeta,
    request_type: type | UnionType | None = None,
    response_type: type[T] | object,
    validate: bool | None = None,
  ) -> StreamManager[T, Any, Any]: ...


@dataclass(kw_only=True, frozen=True)
class StreamEndpoint:
  """Base class for stream endpoints."""

  client: StreamClient

  def subscribe(
    self,
    channel: str,
    parameters: object | None = None,
    *,
    meta: StreamMeta,
    request_type: type | UnionType | None = None,
    response_type: type[T] | object,
    validate: bool | None = None,
  ) -> StreamManager[T, Any, Any]:
    """Subscribe to one stream. Nothing is sent until the result is awaited or entered.

    Args:
      channel: Stream name. Its `.{name}` parts are filled from `parameters`, and left out
        when the parameter is.
      parameters: Values for the stream name.
      meta: What the client needs to know about the stream.
      request_type: Type of `parameters`, used to serialize them.
      response_type: Type of each message. See `RpcEndpoint.request`.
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
