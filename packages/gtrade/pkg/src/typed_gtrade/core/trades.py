"""What gTrade's contract holds and emits, decoded: trades, market orders, and how the
orders ended."""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from typing_extensions import Literal

from typed_core.validation import TypedDict

from . import abi
from .node import parse_bytes, parse_quantity

CancelReason = Literal[
  'NONE',
  'PAUSED',
  'MARKET_CLOSED',
  'SLIPPAGE',
  'TP_REACHED',
  'SL_REACHED',
  'EXPOSURE_LIMITS',
  'PRICE_IMPACT',
  'MAX_LEVERAGE',
  'NO_TRADE',
  'WRONG_TRADE',
  'NOT_HIT',
  'LIQ_REACHED',
  'UNKNOWN',
]
"""Why the contract cancelled an order; `UNKNOWN` for one added since."""
REASONS: Sequence[CancelReason] = (
  'NONE',
  'PAUSED',
  'MARKET_CLOSED',
  'SLIPPAGE',
  'TP_REACHED',
  'SL_REACHED',
  'EXPOSURE_LIMITS',
  'PRICE_IMPACT',
  'MAX_LEVERAGE',
  'NO_TRADE',
  'WRONG_TRADE',
  'NOT_HIT',
  'LIQ_REACHED',
)
MARKET_ORDER_TYPES = {
  0: 'open',
  1: 'close',
  7: 'leverage',
  8: 'increase',
  9: 'decrease',
}


@dataclass(frozen=True, kw_only=True)
class OpenTrade:
  """A position, or a resting order."""

  index: int
  """Its number among the trader's, for `close_trade` and `decrease_position`."""
  pair_index: int
  kind: Literal['position', 'limit', 'stop']
  long: bool
  collateral_index: int
  collateral: int
  """In the token's smallest unit: millionths, for USDC."""
  leverage: Decimal
  open_price: Decimal
  size: Decimal
  """In the pair's base asset."""


@dataclass(frozen=True, kw_only=True)
class PendingOrder:
  """An order that waits for the oracle's price."""

  index: int
  """Its number among the trader's orders, for `cancel_after_timeout`."""
  kind: str
  """`open`, `close`, `increase`, `decrease` or `leverage`; `other` for the rest."""
  pair_index: int
  trade_index: int
  """The trade it changes. Not known yet for an open."""
  long: bool
  collateral: int
  """What an open pays with, in the token's smallest unit; 0 for a close."""
  leverage: Decimal
  price: Decimal
  """The expected one."""
  created_block: int


@dataclass(frozen=True, kw_only=True)
class TraderState:
  """What the contract holds for a trader, all of it at one block."""

  trader: str
  block: int
  trades: Sequence[OpenTrade]
  pending: Sequence[PendingOrder]
  next_trade: int
  """The number that the trader's next trade gets."""
  next_order: int
  """The number that the trader's next order gets."""
  delegate: str | None
  """The agent that may trade for the trader."""
  timeout_blocks: int
  """How many blocks after `created_block` a pending order can be cancelled."""
  changed: Sequence[str]
  """The functions whose code gTrade replaced since this version of the client."""
  missing: Sequence[str]
  """The functions the contract no longer has."""


@dataclass(frozen=True, kw_only=True)
class PlacedOrder:
  """A market order that is on the chain."""

  trader: str
  index: int
  block: int
  transaction: str


@dataclass(frozen=True, kw_only=True)
class Filled:
  """A market order that filled."""

  status: Literal['filled'] = 'filled'
  trade_index: int
  long: bool
  """Whether the position is long."""
  opened: bool
  """Whether it opened the position. Otherwise it closed all or part of it."""
  price: Decimal
  """With spread and price impact, before fees."""
  size: Decimal
  """In the pair's base asset."""
  block: int
  transaction: str
  """The oracle's transaction, not the order's."""


@dataclass(frozen=True, kw_only=True)
class Canceled:
  """A market order that ended without filling."""

  status: Literal['canceled', 'timed_out']
  """`timed_out` when `cancel_after_timeout` ended it."""
  reason: CancelReason | None
  """`None` when it timed out."""
  block: int
  transaction: str


class Log(TypedDict):
  """An event, as a node sends it."""

  address: str
  topics: list[str]
  data: str
  blockNumber: str
  transactionHash: str


class Receipt(TypedDict):
  """What a mined transaction did, as a node sends it."""

  status: str
  """`0x1`, or `0x0` when it reverted: then it did nothing."""
  blockNumber: str
  transactionHash: str
  logs: list[Log]


def price_of(value: int) -> Decimal:
  """A price of the contract."""
  return Decimal(value).scaleb(-10)


def size_of(value: int) -> Decimal:
  """A size of the contract."""
  return Decimal(value).scaleb(-18)


def thousandths(value: int) -> Decimal:
  """A leverage or a percentage of the contract."""
  return Decimal(value).scaleb(-3)


OUTCOMES = (
  abi.MARKET_EXECUTED,
  abi.OPEN_CANCELED,
  abi.CLOSE_CANCELED,
  abi.DECREASE_EXECUTED,
  abi.TIMED_OUT,
)
"""The events that end a market order. Each begins with the order's id."""


def opened(
  values: Sequence[bytes], *, count: int
) -> tuple[list[OpenTrade], list[PendingOrder]]:
  """Those still open, of `count` trades and then orders as the contract answered them."""
  trades = [abi.decode_values([abi.TRADE], value)[0] for value in values[:count]]
  orders = [
    abi.decode_values([abi.PENDING_ORDER], value)[0] for value in values[count:]
  ]
  return (
    [trade_of(trade) for trade in trades if trade[5]],
    [pending_of(order) for order in orders if order[3]],
  )


def trade_of(trade: tuple) -> OpenTrade:
  """A trade, from the contract's tuple `TRADE`."""
  _, index, pair, leverage, long, _, collateral_index, kind = trade[:8]
  collateral, open_price = trade[8:10]
  return OpenTrade(
    index=index,
    pair_index=pair,
    kind='position' if kind == 0 else 'limit' if kind == 1 else 'stop',
    long=long,
    collateral_index=collateral_index,
    collateral=collateral,
    leverage=thousandths(leverage),
    open_price=price_of(open_price),
    size=size_of(trade[13]),
  )


def pending_of(order: tuple) -> PendingOrder:
  """A pending order, from the contract's tuple `PENDING_ORDER`."""
  trade, _, index, _, kind, created_block, _ = order
  return PendingOrder(
    index=index,
    kind=MARKET_ORDER_TYPES.get(kind, 'other'),
    pair_index=trade[2],
    trade_index=trade[1],
    long=trade[4],
    collateral=trade[8],
    leverage=thousandths(trade[3]),
    price=price_of(trade[9]),
    created_block=created_block,
  )


def placed_of(log: Log) -> PlacedOrder:
  """The order whose placement an event tells."""
  ((trader, index),) = abi.decode_values([abi.ORDER_ID], parse_bytes(log['data']))
  return PlacedOrder(
    trader=trader,
    index=index,
    block=parse_quantity(log['blockNumber']),
    transaction=log['transactionHash'],
  )


def outcome_of(log: Log, data: bytes) -> Filled | Canceled:
  """How an order ended, from one of the `OUTCOMES`."""
  event, *indexed = log['topics']
  block, transaction = parse_quantity(log['blockNumber']), log['transactionHash']
  reason = 0
  if event == abi.topic(abi.MARKET_EXECUTED):
    types = [abi.ORDER_ID, abi.TRADE, 'bool', 'uint256', 'uint256']
    _, trade, opened, _, price = abi.decode_values(types, data)
    return Filled(
      trade_index=parse_quantity(indexed[1]),
      long=trade[4],
      opened=opened,
      price=price_of(price),
      size=size_of(trade[13]),
      block=block,
      transaction=transaction,
    )
  elif event == abi.topic(abi.DECREASE_EXECUTED):
    types = [abi.ORDER_ID, 'uint8', 'uint256', 'bool', *['uint256'] * 4, abi.DECREASE]
    values = abi.decode_values(types, data)
    reason, impact = values[1], values[-1][5]
    if reason == 0:
      return Filled(
        trade_index=parse_quantity(indexed[2]),
        long=values[3],
        opened=False,
        price=price_of(impact[5]),
        size=size_of(impact[0]),
        block=block,
        transaction=transaction,
      )
  elif event == abi.topic(abi.TIMED_OUT):
    return Canceled(
      status='timed_out', reason=None, block=block, transaction=transaction
    )
  else:
    _, reason = abi.decode_values([abi.ORDER_ID, 'uint8'], data)
  return Canceled(
    status='canceled',
    reason=REASONS[reason] if reason < len(REASONS) else 'UNKNOWN',
    block=block,
    transaction=transaction,
  )
