"""Base endpoint class for KuCoin's order entry over WebSocket: one `{id, op, args}` frame
per call, answered by an id-correlated reply frame.

Every generated `streams.trade_ws.*` (Classic, `/v1/private`) and `streams.uta_trade.*`
(UTA, `/v2/private`) method mixes onto a subclass of this class. It only serializes the
generated `Request` into `args` and hands `op` (the spec's `path`) to its
`TradeWsClient`; the connection, its authentication, id correlation and error mapping live
in `core/transport/trade_ws.py`.
"""

from typing_extensions import Any, NotRequired, Protocol, Self, TypedDict, TypeVar, cast
from dataclasses import dataclass
from types import UnionType
import json

from typed_core.validation import validator

T = TypeVar('T')


class Meta(TypedDict):
  """`trade_ws`'s own `meta` shape (`codegen/config.toml` `[cores.trade_ws].meta`)."""

  signed: NotRequired[bool]
  """Declared `true` on every trade op. Both connections authenticate once, at connect
  time, so nothing is signed per call."""


class TradeWsClient(Protocol):
  """Structural interface a transport implements to back a `TradeWsEndpoint`."""

  async def authed_request(
    self,
    op: str,
    args: Any = None,
    *,
    validator: 'validator[T] | None' = None,
    validate: bool | None = None,
  ) -> T:
    """Send one `{id, op, args}` frame and return its validated reply frame.

    Raises:
      AuthError: The client has no credentials, or KuCoin refused them.
      NetworkError: The connection dropped, or no reply came in time, after the frame
        may have been sent: the outcome is unknown.
      ApiError: KuCoin answered with a non-success `code`.
    """
    ...

  async def __aenter__(self) -> Self: ...

  async def __aexit__(self, exc_type, exc_value, traceback): ...


@dataclass(kw_only=True, frozen=True)
class TradeWsEndpoint:
  """Base class for order-entry-over-WebSocket endpoints -- the resolved `trade_ws` core."""

  client: TradeWsClient

  async def __aenter__(self) -> Self:
    await self.client.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    await self.client.__aexit__(exc_type, exc_value, traceback)

  async def request(
    self,
    request: Any = None,
    *,
    path: str,
    meta: Meta,
    validate: bool | None = None,
    request_type: type[Any] | UnionType | None = None,
    response_type: type[T] | UnionType | None = None,
  ) -> T:
    """Send one trade op: serialize `request` through `request_type`'s validator (ADR
    0020/S28) into `args`, and return the whole reply frame, validated against
    `response_type`.

    Args:
      request: The generated `Request` value (the op's `args`).
      path: The op (`uta.order`, `futures.cancel`, ...).
      meta: Declared for shape parity with the REST core; unread (see `Meta`).
      validate: Per-call override of reply validation.
      request_type: The generated request type, used to serialize `request`.
      response_type: The generated reply-frame type, used to validate the reply.
    """
    args = (
      json.loads(validator(cast(type, request_type)).dump(request))
      if request_type is not None and request is not None
      else None
    )
    response_validator = (
      validator(cast(type, response_type)) if response_type is not None else None
    )
    return await self.client.authed_request(
      path, args, validator=response_validator, validate=validate
    )
