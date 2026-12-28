"""Decoding of the events the exchange logs in a transaction."""

from typing_extensions import Iterator, NamedTuple, Sequence
from collections import defaultdict, deque
from decimal import Decimal
from struct import Struct, error as StructError

from .events import (
  DIRECTIONS,
  KINDS,
  SIDES,
  ConditionalCancelled,
  ConditionalExecuted,
  ConditionalPlaced,
  Event,
  OrderFilled,
  OrderPlaced,
  OrderReduced,
  OrderRejected,
  OrderResidualDiscarded,
  OtherEvent,
  TradeSummary,
)
from .instructions import discriminator
from .units import from_lots, from_ticks, usdc

REDUCE_ONLY = 1 << 7
"""The order flag of a reduce-only order."""

EVENT_NAMES = (
  'SlotContext',
  'Header',
  'OrderPlaced',
  'OrderFilled',
  'OrderRejected',
  'SplineFilled',
  'TradeSummary',
  'OrderModified',
  'MarketSummary',
  'TraderRegistered',
  'TraderCollateralTransferred',
  'TraderActivated',
  'TraderDeactivated',
  'TraderFundsDeposited',
  'TraderFundsWithdrawn',
  'TraderFundsWithdrawnEnqueued',
  'TraderFundsWithdrawnDropped',
  'TraderWithdrawCancelled',
  'TraderFundingSettled',
  'SplineRegistered',
  'SplineActivated',
  'SplineDeactivated',
  'SplinePriceUpdated',
  'SplineParametersUpdated',
  'MarketAdded',
  'MarketStatusChanged',
  'MarketParametersUpdated',
  'FundingParametersUpdated',
  'FeesClaimed',
  'PricesUpdated',
  'LiquidationTransferSummary',
  'LiquidationTransfer',
  'Liquidation',
  'CloseMatchedPositions',
  'NameSuccessor',
  'ClaimAuthority',
  'WithdrawStateTransition',
  'PnL',
  'StopLossPlaced',
  'StopLossCancelled',
  'StopLossExecuted',
  'ExchangeStatusChanged',
  'TraderCapabilitiesEnabled',
  'TraderFundsWithdrawnFeePayment',
  'OrderPacket',
  'SetPermission',
  'AuthorityChanged',
  'TraderDelegated',
  'AdminParameterUpdated',
  'TraderFeesUpdated',
  'MarketClosed',
  'MarketDeleted',
  'EscrowAccountCreated',
  'EscrowRequestCreated',
  'EscrowRequestAccepted',
  'EscrowRequestCancelled',
  'SplinePriceUpdatedWithOrdering',
  'SplineParametersUpdatedWithOrdering',
  'TriggerOrderPlaced',
  'TriggerOrderCancelled',
  'TriggerOrderExecuted',
  'PingInvalidated',
  'PingActivated',
  'SplinePositionLimitsConfigUpdated',
  'MarketTombstoned',
  'ShutdownClosePositions',
  'OrderResidualDiscarded',
  'SpotCollateralDeposited',
  'SpotCollateralWithdrawn',
  'SpotCollateralLiquidated',
  'Reserved70',
  'AdditionalFeeAccrued',
  'SpotAssetPriceUpdated',
  'LockedDepositChanged',
  'FundingParametersUpdatedWithClamp',
  'TraderPreferenceBitsUpdated',
  'LiquidationWithFee',
  'MarketInitialized',
)
"""Every event, by the byte it starts with."""

REDUCED_REASONS = (
  'UserRequested',
  'AuthorityForced',
  'SelfTradeCancelProvide',
  'SelfTradeDecrementTake',
  'Expired',
  'ReduceOnlyInvalidated',
  'RiskCapacityExceeded',
  'BookCapacityEvicted',
  'Tombstone',
  'TopOfBookOutOfBounds',
  'StopLossCascade',
  'ReduceOnlyUnfillable',
)
DISCARDED_REASONS = ('OutsideExecutionPriceBand',)

LOG = discriminator('log')
LOG_EVENT_LENGTHS = discriminator('log_event_lengths')

HEADER = Struct('<QQ16sIIbB')
PLACED = Struct('<IBQQ16sQqQQ')
FILLED = Struct('<QBQQQQ32s')
SPLINE_FILLED = Struct('<QBQQQ32s')
REJECTED = Struct('<I16sQBQ32s')
SUMMARY = Struct('<32sQQBQQQqqq')
DISCARDED = Struct('<16sQBQB')
REDUCED = Struct('<QQqqQB')
STOP_LOSS_PLACED = Struct('<32sQQQQQQBBBQ32sB')
STOP_LOSS = Struct('<32sQQQB')
TRIGGER_PLACED = Struct('<32sQQQBQQBBBQQQ?BB')
TRIGGER = Struct('<32sQQQBB')


class Header(NamedTuple):
  """The market the events that follow are of."""

  symbol: str
  tick_size: int
  decimals: int

  def price(self, ticks: int) -> Decimal:
    """The price of some ticks."""
    return from_ticks(ticks, tick_size=self.tick_size, decimals=self.decimals)

  def size(self, lots: int) -> Decimal:
    """The size of some lots."""
    return from_lots(lots, decimals=self.decimals)


def text(data: bytes) -> str:
  """A name padded with zeros."""
  return data.rstrip(b'\0').decode(errors='replace')


def reason_name(reasons: Sequence[str], index: int) -> str:
  """The name of a reason, or its number when it is newer than this list."""
  return reasons[index] if index < len(reasons) else str(index)


def address(data: bytes) -> str:
  """An address, in base58."""
  from solders.pubkey import Pubkey

  return str(Pubkey.from_bytes(data))


def decode_header(body: bytes) -> Header | None:
  """Decode the event that starts those of a market, if it can be read."""
  if len(body) >= HEADER.size:
    _, _, symbol, _, tick_size, decimals, _ = HEADER.unpack_from(body)
    return Header(text(symbol), tick_size, decimals)


def decode_event(name: str, body: bytes, market: Header) -> Event:
  """Decode one event of a market."""
  match name:
    case 'OrderPlaced':
      _, flags, sequence, _, client, ticks, lots, last_slot, _ = PLACED.unpack_from(
        body
      )
      return OrderPlaced(
        symbol=market.symbol,
        side='bid' if lots > 0 else 'ask',
        price=market.price(ticks),
        size=market.size(abs(lots)),
        sequence=sequence,
        client_id=int.from_bytes(client, 'little'),
        reduce_only=bool(flags & REDUCE_ONLY),
        last_valid_slot=last_slot or None,
      )
    case 'OrderFilled':
      sequence, side, ticks, lots, quote, left, maker = FILLED.unpack_from(body)
      return OrderFilled(
        symbol=market.symbol,
        maker=address(maker),
        maker_side=SIDES[side],
        price=market.price(ticks),
        size=market.size(lots),
        quote=usdc(quote),
        sequence=sequence,
        remaining=market.size(left),
      )
    case 'SplineFilled':
      sequence, side, ticks, lots, quote, maker = SPLINE_FILLED.unpack_from(body)
      return OrderFilled(
        symbol=market.symbol,
        maker=address(maker),
        maker_side=SIDES[side],
        price=market.price(ticks),
        size=market.size(lots),
        quote=usdc(quote),
        sequence=sequence,
        remaining=None,
      )
    case 'OrderRejected':
      index, client, ticks, side, lots, reason = REJECTED.unpack_from(body)
      return OrderRejected(
        symbol=market.symbol,
        index=index,
        side=SIDES[side],
        price=market.price(ticks),
        size=market.size(lots),
        client_id=int.from_bytes(client, 'little'),
        reason=text(reason),
      )
    case 'OrderResidualDiscarded':
      client, ticks, side, lots, reason = DISCARDED.unpack_from(body)
      return OrderResidualDiscarded(
        symbol=market.symbol,
        side=SIDES[side],
        price=market.price(ticks),
        size=market.size(lots),
        client_id=int.from_bytes(client, 'little'),
        reason=reason_name(DISCARDED_REASONS, reason),
      )
    case 'OrderModified':
      sequence, ticks, lots, _, left, reason = REDUCED.unpack_from(body)
      return OrderReduced(
        symbol=market.symbol,
        price=market.price(ticks),
        sequence=sequence,
        size=market.size(abs(lots)),
        remaining=market.size(left),
        reason=reason_name(REDUCED_REASONS, reason),
      )
    case 'TradeSummary':
      trader, _, _, side, lots, quote, fee, position, _, collateral = (
        SUMMARY.unpack_from(body)
      )
      return TradeSummary(
        symbol=market.symbol,
        trader=address(trader),
        side=SIDES[side],
        size=market.size(lots),
        quote=usdc(quote),
        fee=usdc(fee),
        position=market.size(position),
        collateral=usdc(collateral),
      )
    case _:
      return decode_conditional_placed(name, body, market)


def decode_conditional_placed(name: str, body: bytes, market: Header) -> Event:
  """Decode the placing of a stop loss or a conditional order."""
  match name:
    case 'StopLossPlaced':
      trader, _, _, asset, trigger, execution, lots, side, direction, _, _, _, kind = (
        STOP_LOSS_PLACED.unpack_from(body)
      )
      return ConditionalPlaced(
        asset_id=asset,
        trader=address(trader),
        index=None,
        direction=DIRECTIONS[direction],
        side=SIDES[side],
        kind=KINDS[kind],
        trigger_price=market.price(trigger),
        execution_price=market.price(execution),
        size=market.size(lots),
        percent=None,
      )
    case 'TriggerOrderPlaced':
      trader, _, _, asset, index, *order, by_percent, percent, _ = (
        TRIGGER_PLACED.unpack_from(body)
      )
      trigger, execution, side, direction, kind, lots, _, _ = order
      return ConditionalPlaced(
        asset_id=asset,
        trader=address(trader),
        index=index,
        direction=DIRECTIONS[direction],
        side=SIDES[side],
        kind=KINDS[kind],
        trigger_price=market.price(trigger),
        execution_price=market.price(execution),
        size=None if by_percent else market.size(lots),
        percent=percent if by_percent else None,
      )
    case _:
      return OtherEvent(name=name)


def decode_other(name: str, body: bytes) -> Event:
  """Decode an event that does not need its market."""
  match name:
    case 'StopLossCancelled' | 'StopLossExecuted':
      trader, _, _, asset, direction = STOP_LOSS.unpack_from(body)
      index = None
    case 'TriggerOrderCancelled' | 'TriggerOrderExecuted':
      trader, _, _, asset, index, direction = TRIGGER.unpack_from(body)
    case _:
      return OtherEvent(name=name)
  Ended = ConditionalCancelled if name.endswith('Cancelled') else ConditionalExecuted
  return Ended(
    asset_id=asset,
    trader=address(trader),
    index=index,
    direction=DIRECTIONS[direction],
  )


def split_events(logs: Sequence[bytes]) -> Iterator[bytes]:
  """Split what the exchange logged into events, whose lengths it logs apart."""
  batches: list[tuple[int, bytes]] = []
  lengths: defaultdict[int, deque[tuple[int, ...]]] = defaultdict(deque)
  for data in logs:
    tag, body = data[:8], data[16:]
    batch, count = (int.from_bytes(data[i : i + 4], 'little') for i in (8, 12))
    if tag == LOG:
      batches.append((batch, body))
    elif tag == LOG_EVENT_LENGTHS:
      count = min(count, len(body) // 2)
      lengths[batch].append(Struct(f'<{count}H').unpack_from(body))
  for batch, body in batches:
    if lengths[batch]:
      for length in lengths[batch].popleft():
        yield body[:length]
        body = body[length:]


def decode_events(logs: Sequence[bytes]) -> Iterator[Event]:
  """Decode what the exchange logged during one instruction. An event that cannot be read, as
  after an upgrade of the program, is an `OtherEvent`.

  Args:
    logs: The data of the instructions it sent itself, in order.
  """
  market: Header | None = None
  for event in split_events(logs):
    known = event and event[0] < len(EVENT_NAMES)
    name = EVENT_NAMES[event[0]] if known else 'Unknown'
    if name == 'Header':
      market = decode_header(event[1:])
    elif name == 'SlotContext':
      pass
    else:
      try:
        if market is None or name.endswith(('Cancelled', 'Executed')):
          decoded = decode_other(name, event[1:])
        else:
          decoded = decode_event(name, event[1:], market)
      except (IndexError, StructError):
        decoded = OtherEvent(name=name)
      yield decoded
