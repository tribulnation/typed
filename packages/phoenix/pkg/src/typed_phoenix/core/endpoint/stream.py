"""Base class of the WebSocket channels."""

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

T = TypeVar('T')


class StreamMeta(TypedDict):
  """What the client needs to know about a channel; `{}` for a public one without
  parameters."""

  auth: NotRequired[Literal['session']]
  """The channel needs a login."""
  push: NotRequired[str]
  """The channel its messages name, when it is not the one subscribed to."""
  route: NotRequired[dict[str, str]]
  """The message field that repeats each of these parameters, such as
  `{'marketSymbol': 'symbol'}`: how a message finds its subscription."""
  whole: NotRequired[bool]
  """Without the parameters of `route` it follows everything, and its messages do not say so:
  that form has a connection of its own, or both would get the messages of the other."""


class StreamClient(Protocol):
  """What backs a `StreamEndpoint`."""

  def subscribe(
    self,
    channel: str,
    params: Mapping[str, Any],
    *,
    meta: StreamMeta,
    validator: validator[T],
    validate: bool | None = None,
  ) -> StreamManager[T, Any, Any]:
    """Subscribe to one channel.

    Args:
      channel: Channel name.
      params: Its parameters.
      meta: What the client needs to know about the channel.
      validator: Validator of each message.
      validate: Override the client's default validation.
    """
    ...


@dataclass(kw_only=True, frozen=True)
class StreamEndpoint:
  """Base class of the WebSocket channels."""

  client: StreamClient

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
      parameters: Its parameters, if it has any.
      meta: What the client needs to know about the channel.
      validate: Override the client's default validation.
      request_type: Type of `parameters`.
      response_type: Type of each message.
    """
    return self.client.subscribe(
      channel,
      dump_request(parameters, request_type),
      meta=meta,
      validator=validator(response_type),  # type: ignore[type-var]
      validate=validate,
    )
