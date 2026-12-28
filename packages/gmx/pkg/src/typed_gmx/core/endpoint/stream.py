"""Base endpoint class of the stream's channels."""

from typing_extensions import Any, Protocol, TypeVar
from types import UnionType

from typed_core.util import StreamManager

from .base import Client, Endpoint

T = TypeVar('T', default=Any)


class StreamClient(Client, Protocol):
  """What the stream's transport implements."""

  def subscribe(self, channel: str) -> 'StreamManager[Any, Any, Any]':
    """Subscribe to a channel, for its frames as they come."""
    ...


class StreamEndpoint(Endpoint[StreamClient]):
  """Base class of the stream's channels."""

  def subscribe(
    self,
    channel: str,
    parameters: None = None,
    *,
    validate: bool | None = None,
    response_type: type[T] | UnionType | None = None,
  ) -> 'StreamManager[T, Any, Any]':
    """Subscribe to `channel`, whose name carries all its parameters."""
    return self.client.subscribe(channel).map(
      lambda frame: self.validated(frame, response_type, validate)
    )
