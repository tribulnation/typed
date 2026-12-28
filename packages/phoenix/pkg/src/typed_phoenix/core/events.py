"""What the exchange did in a transaction."""

from typing_extensions import Literal
from dataclasses import dataclass
from decimal import Decimal

Side = Literal['bid', 'ask']
Direction = Literal['above', 'below']
"""Whether a trigger waits for the price to rise above it or to fall below it."""
TriggerKind = Literal['ioc', 'limit']

SIDES: tuple[Side, ...] = ('bid', 'ask')
DIRECTIONS: tuple[Direction, ...] = ('above', 'below')
KINDS: tuple[TriggerKind, ...] = ('ioc', 'limit')


@dataclass(frozen=True, kw_only=True)
class OrderPlaced:
  """An order rests in the book."""

  symbol: str
  side: Side
  price: Decimal
  size: Decimal
  """What rests, after any fill."""
  sequence: int
  """With the price, what cancels it."""
  client_id: int
  reduce_only: bool
  last_valid_slot: int | None


@dataclass(frozen=True, kw_only=True)
class OrderFilled:
  """A resting order or an on-chain market maker was hit."""

  symbol: str
  maker: str
  """The trader account that was resting."""
  maker_side: Side
  price: Decimal
  size: Decimal
  quote: Decimal
  """In USDC."""
  sequence: int
  """The resting order's, or the market maker's own."""
  remaining: Decimal | None
  """What is left of the resting order; `None` for a market maker."""


@dataclass(frozen=True, kw_only=True)
class OrderRejected:
  """An order was not placed, though the transaction succeeded."""

  symbol: str
  index: int
  """Its position among the orders of the instruction."""
  side: Side
  price: Decimal
  size: Decimal
  client_id: int
  reason: str


@dataclass(frozen=True, kw_only=True)
class OrderResidualDiscarded:
  """What was left of an order was dropped instead of resting."""

  symbol: str
  side: Side
  price: Decimal
  size: Decimal
  """What was dropped."""
  client_id: int
  reason: str
  """Such as `OutsideExecutionPriceBand`."""


@dataclass(frozen=True, kw_only=True)
class OrderReduced:
  """A resting order was cancelled, whole or in part."""

  symbol: str
  price: Decimal
  sequence: int
  size: Decimal
  """What was cancelled."""
  remaining: Decimal
  reason: str
  """Such as `UserRequested` or `Expired`."""


@dataclass(frozen=True, kw_only=True)
class TradeSummary:
  """What an order traded in all, and the position it left."""

  symbol: str
  trader: str
  """The trader account. It can be another trader's, whose resting orders your transaction
  happened to match."""
  side: Side
  size: Decimal
  quote: Decimal
  """In USDC."""
  fee: Decimal
  """In USDC."""
  position: Decimal
  """After the trade; negative when short."""
  collateral: Decimal
  """In USDC, after the trade."""


@dataclass(frozen=True, kw_only=True)
class ConditionalPlaced:
  """A stop loss or a conditional order waits for its price."""

  asset_id: int
  """The market's number."""
  trader: str
  """The trader account."""
  index: int | None
  """What cancels it; `None` for a stop loss, which its direction cancels."""
  direction: Direction
  side: Side
  kind: TriggerKind
  trigger_price: Decimal
  execution_price: Decimal
  size: Decimal | None
  """`None` when it closes a share of the position."""
  percent: int | None
  """The share of the position it closes."""


@dataclass(frozen=True, kw_only=True)
class ConditionalCancelled:
  """A stop loss or a conditional order was removed."""

  asset_id: int
  """The market's number."""
  trader: str
  index: int | None
  direction: Direction


@dataclass(frozen=True, kw_only=True)
class ConditionalExecuted:
  """A stop loss or a conditional order was triggered."""

  asset_id: int
  """The market's number."""
  trader: str
  index: int | None
  direction: Direction


@dataclass(frozen=True, kw_only=True)
class OtherEvent:
  """An event that is not decoded."""

  name: str


Event = (
  OrderPlaced
  | OrderFilled
  | OrderRejected
  | OrderResidualDiscarded
  | OrderReduced
  | TradeSummary
  | ConditionalPlaced
  | ConditionalCancelled
  | ConditionalExecuted
  | OtherEvent
)
