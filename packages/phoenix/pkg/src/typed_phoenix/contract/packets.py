"""The bytes of orders and triggers."""

from typing_extensions import Literal, Sequence
from dataclasses import dataclass
from decimal import Decimal

from ..core.events import KINDS, SIDES, Side, TriggerKind
from ..core.instructions import option, u8, u64, u128
from .exchange import Market, lots, ticks

SelfTrade = Literal['abort', 'cancel_provide', 'decrement_take']
"""When an order would trade with one of the same trader's: fail, cancel the resting one, or
take its size off both."""

PostOnly = Literal['reject', 'slide']
"""When an order that may only rest would trade: refuse it, or place it at the best price that
rests. Refusing it fails the whole transaction, except in `place_multi_limit`, which leaves
out only that order."""

SELF_TRADES: tuple[SelfTrade, ...] = ('abort', 'cancel_provide', 'decrement_take')
POST_ONLYS: tuple[PostOnly, ...] = ('reject', 'slide')


def choice_byte(name: str, value: str, choices: Sequence[str]) -> bytes:
  """The encoded position of a value among the ones allowed.

  Raises:
    ValueError: It is not one of them.
  """
  if value not in choices:
    allowed = ' or '.join(repr(choice) for choice in choices)
    raise ValueError(f'`{name}` must be {allowed}, not {value!r}')
  return u8(choices.index(value))


def side_byte(side: Side) -> bytes:
  """An encoded side."""
  return choice_byte('side', side, SIDES)


def flags_byte(reduce_only: bool) -> bytes:
  """The encoded flags of an order."""
  return u8(128 if reduce_only else 0)


@dataclass(frozen=True, kw_only=True)
class Trigger:
  """What to trade once the mark price reaches a level."""

  side: Side
  trigger_price: Decimal
  execution_price: Decimal
  """The worst price to accept."""
  kind: TriggerKind = 'ioc'
  """Whether what does not trade at once is dropped, or rests in the book."""


def trigger_bytes(market: Market, trigger: Trigger | None, *, below: bool) -> bytes:
  """An encoded trigger, or its absence.

  Args:
    below: Whether it waits for the price to fall to it, instead of rising to it.
  """
  if trigger is None:
    return option(None)
  else:
    return option(
      u8(below)
      + side_byte(trigger.side)
      + choice_byte('kind', trigger.kind, KINDS)
      + u64(ticks(market, trigger.trigger_price))
      + u64(ticks(market, trigger.execution_price))
    )


def triggers_bytes(
  market: Market, *, above: Trigger | None, below: Trigger | None
) -> bytes:
  """The encoded triggers of a conditional order.

  Raises:
    ValueError: There is none.
  """
  if above is None and below is None:
    raise ValueError('A conditional order needs a trigger')
  return trigger_bytes(market, above, below=False) + trigger_bytes(
    market, below, below=True
  )


def price_bytes(market: Market, price: Decimal | None) -> bytes:
  """An encoded price that may be missing."""
  return option(None if price is None else u64(ticks(market, price)))


def slot_bytes(last_valid_slot: int | None) -> bytes:
  """The encoded last slot of an order that may not expire.

  Raises:
    ValueError: It is not positive.
  """
  if last_valid_slot is not None and last_valid_slot < 1:
    raise ValueError(f'The last valid slot must be positive, not {last_valid_slot}')
  return option(None if last_valid_slot is None else u64(last_valid_slot))


def limit_packet(
  market: Market,
  *,
  side: Side,
  price: Decimal,
  size: Decimal,
  post_only: PostOnly | None,
  reduce_only: bool,
  self_trade: SelfTrade,
  client_id: int,
  last_valid_slot: int | None,
  cancel_existing: bool,
) -> bytes:
  """An order that rests until it is filled or cancelled."""
  order = side_byte(side) + u64(ticks(market, price)) + u64(lots(market, size))
  end = slot_bytes(last_valid_slot) + flags_byte(reduce_only) + u8(cancel_existing)
  if post_only is None:
    behavior = choice_byte('self_trade', self_trade, SELF_TRADES) + option(None)
    return b'\1' + order + behavior + u128(client_id) + end
  else:
    return (
      b'\0'
      + order
      + u128(client_id)
      + choice_byte('post_only', post_only, POST_ONLYS)
      + end
    )


def market_packet(
  market: Market,
  *,
  side: Side,
  size: Decimal,
  price: Decimal | None,
  min_size: Decimal | None,
  reduce_only: bool,
  self_trade: SelfTrade,
  client_id: int,
  last_valid_slot: int | None,
  cancel_existing: bool,
) -> bytes:
  """An order that trades at once, and drops what does not."""
  return (
    b'\2'
    + side_byte(side)
    + price_bytes(market, price)
    + u64(lots(market, size))
    + option(None)
    + u64(0 if min_size is None else lots(market, min_size))
    + u64(0)
    + choice_byte('self_trade', self_trade, SELF_TRADES)
    + option(None)
    + u128(client_id)
    + slot_bytes(last_valid_slot)
    + flags_byte(reduce_only)
    + u8(cancel_existing)
  )
