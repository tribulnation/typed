"""Orders that wait for the mark price to reach a level."""

from typing_extensions import overload
from decimal import Decimal

from ..core.events import DIRECTIONS, KINDS, Direction, Side
from ..core.instructions import (
  ETERNAL,
  SYSTEM,
  Instruction,
  conditional_orders_account,
  discriminator,
  instruction,
  option,
  payer,
  readonly,
  signer,
  stop_loss_account,
  u8,
  u32,
  u64,
  writable,
)
from .exchange import (
  Builder,
  Exchange,
  book_accounts,
  config_accounts,
  find_market,
  index_accounts,
  lots,
  ticks,
)
from .packets import (
  PostOnly,
  SelfTrade,
  Trigger,
  choice_byte,
  limit_packet,
  side_byte,
  triggers_bytes,
)


class Conditionals(Builder):
  """Builds the instructions of stop losses, take profits and other conditional orders.

  A conditional order has up to two triggers, one `above` the price and one `below` it. It
  needs an account to be kept in, made once with `create_account`. A stop loss is an older
  kind, one per market and direction, which needs none and always closes the whole position.
  """

  def _orders_account(self, subaccount: int) -> str:
    """Where a trader account's conditional orders are kept."""
    return conditional_orders_account(self._trader(subaccount))

  def create_account(
    self, exchange: Exchange, *, capacity: int = 32, subaccount: int = 0
  ) -> Instruction:
    """Make room for conditional orders. Needed once, and costs a deposit in SOL.

    Args:
      exchange: What `client.exchange.get()` returned.
      capacity: How many it holds at once, from 1 to 191.
      subaccount: 0 is the cross-margin account, others are isolated.

    Raises:
      ValueError: The capacity is out of range.
      AuthError: The client has no wallet.
    """
    if not 1 <= capacity <= 191:
      raise ValueError(f'The capacity must be between 1 and 191, not {capacity}')
    accounts = [
      *config_accounts(exchange),
      payer(self._signing_key),
      readonly(self._owner),
      readonly(self._trader(subaccount)),
      writable(self._orders_account(subaccount)),
      readonly(SYSTEM),
    ]
    data = discriminator('create_conditional_orders_account') + u8(capacity)
    return instruction(ETERNAL, accounts, data)

  @overload
  def place(
    self,
    exchange: Exchange,
    symbol: str,
    *,
    above: Trigger | None = None,
    below: Trigger | None = None,
    size: Decimal,
    subaccount: int = 0,
  ) -> Instruction: ...
  @overload
  def place(
    self,
    exchange: Exchange,
    symbol: str,
    *,
    above: Trigger | None = None,
    below: Trigger | None = None,
    percent: int,
    subaccount: int = 0,
  ) -> Instruction: ...
  def place(
    self,
    exchange: Exchange,
    symbol: str,
    *,
    above: Trigger | None = None,
    below: Trigger | None = None,
    size: Decimal | None = None,
    percent: int | None = None,
    subaccount: int = 0,
  ) -> Instruction:
    """Place a conditional order on the open position.

    Args:
      exchange: What `client.exchange.get()` returned.
      symbol: The market, such as `SOL`.
      above: What to trade when the price rises to a level.
      below: What to trade when the price falls to a level.
      size: How much to close, in units of the asset.
      percent: Instead of `size`, how much of the position to close, from 1 to 100.
      subaccount: 0 is the cross-margin account, others are isolated.

    Raises:
      ValueError: There is no trigger, not exactly one of `size` and `percent`, a price is
        off tick, the size off lot, or the market does not exist.
      AuthError: The client has no wallet.
    """
    if (size is None) == (percent is None):
      raise ValueError('Give either `size` or `percent`')
    if percent is not None and not 1 <= percent <= 100:
      raise ValueError(f'The percent must be between 1 and 100, not {percent}')
    market = find_market(exchange, symbol)
    accounts = [
      *config_accounts(exchange),
      payer(self._signing_key),
      writable(self._trader(subaccount)),
      writable(exchange['keys']['perpAssetMap']),
      *index_accounts(exchange),
      *book_accounts(market),
      signer(self._signing_key),
      writable(self._orders_account(subaccount)),
      readonly(SYSTEM),
    ]
    data = (
      discriminator('place_position_conditional_order')
      + u32(market['assetId'])
      + triggers_bytes(market, above=above, below=below)
      + option(None if size is None else u64(lots(market, size)))
      + option(None if percent is None else u8(percent))
    )
    return instruction(ETERNAL, accounts, data)

  def attach(
    self,
    exchange: Exchange,
    symbol: str,
    order: tuple[Decimal, int],
    *,
    above: Trigger | None = None,
    below: Trigger | None = None,
    subaccount: int = 0,
  ) -> Instruction:
    """Attach a conditional order to a resting one, for what that one fills.

    Args:
      exchange: What `client.exchange.get()` returned.
      symbol: The market, such as `SOL`.
      order: The price and sequence number of the resting order, as `OrderPlaced` has them.
      above: What to trade when the price rises to a level.
      below: What to trade when the price falls to a level.
      subaccount: 0 is the cross-margin account, others are isolated.

    Raises:
      ValueError: There is no trigger, a price is off tick, or the market does not exist.
      AuthError: The client has no wallet.
    """
    market = find_market(exchange, symbol)
    accounts = [
      *config_accounts(exchange),
      writable(self._trader(subaccount)),
      signer(self._signing_key),
      writable(market['marketPubkey']),
      writable(self._orders_account(subaccount)),
      payer(self._signing_key),
      *index_accounts(exchange),
      readonly(SYSTEM),
    ]
    price, sequence = order
    data = (
      discriminator('place_attached_conditional_order')
      + u64(ticks(market, price))
      + u64(sequence)
      + u32(market['assetId'])
      + triggers_bytes(market, above=above, below=below)
    )
    return instruction(ETERNAL, accounts, data)

  def place_limit(
    self,
    exchange: Exchange,
    symbol: str,
    *,
    side: Side,
    price: Decimal,
    size: Decimal,
    above: Trigger | None = None,
    below: Trigger | None = None,
    post_only: PostOnly | None = None,
    reduce_only: bool = False,
    self_trade: SelfTrade = 'abort',
    client_id: int = 0,
    last_valid_slot: int | None = None,
    cancel_existing: bool = False,
    subaccount: int = 0,
  ) -> Instruction:
    """Place an order together with a conditional one, for what it fills.

    The arguments are those of `orders.place_limit`, plus what to trade when the price rises
    to a level (`above`) or falls to one (`below`).

    Raises:
      ValueError: There is no trigger, a price is off tick, the size off lot, or the market
        does not exist.
      AuthError: The client has no wallet.
    """
    market = find_market(exchange, symbol)
    packet = limit_packet(
      market,
      side=side,
      price=price,
      size=size,
      post_only=post_only,
      reduce_only=reduce_only,
      self_trade=self_trade,
      client_id=client_id,
      last_valid_slot=last_valid_slot,
      cancel_existing=cancel_existing,
    )
    accounts = [
      *self._order_accounts(exchange, market, subaccount=subaccount),
      payer(self._signing_key),
      writable(self._orders_account(subaccount)),
      readonly(SYSTEM),
    ]
    data = (
      discriminator('place_limit_order_with_conditionals')
      + packet
      + u64(0)
      + triggers_bytes(market, above=above, below=below)
    )
    return instruction(ETERNAL, accounts, data)

  def cancel(
    self,
    exchange: Exchange,
    symbol: str,
    index: int,
    *,
    above: bool = True,
    below: bool = True,
    subaccount: int = 0,
  ) -> Instruction:
    """Cancel a conditional order. Cancelling one that is not there succeeds too: only
    `ConditionalCancelled` in the receipt proves it.

    Args:
      exchange: What `client.exchange.get()` returned.
      symbol: The market, such as `SOL`.
      index: Its number, as `ConditionalPlaced` has it.
      above: Cancel the trigger above the price.
      below: Cancel the trigger below the price.
      subaccount: 0 is the cross-margin account, others are isolated.

    Raises:
      ValueError: The index is out of range, both triggers are left, or the market does not
        exist.
      AuthError: The client has no wallet.
    """
    if not 1 <= index <= 191:
      raise ValueError(f'The index must be between 1 and 191, not {index}')
    if not (above or below):
      raise ValueError('Cancel the trigger `above`, the one `below`, or both')
    market = find_market(exchange, symbol)
    accounts = [
      *config_accounts(exchange),
      writable(self._trader(subaccount)),
      signer(self._signing_key),
      writable(market['marketPubkey']),
      writable(self._orders_account(subaccount)),
    ]
    data = discriminator('cancel_conditional_order') + u8(index) + u8(above) + u8(below)
    return instruction(ETERNAL, accounts, data)

  def place_stop_loss(
    self,
    exchange: Exchange,
    symbol: str,
    trigger: Trigger,
    *,
    direction: Direction,
    subaccount: int = 0,
  ) -> Instruction:
    """Close the whole position when the price reaches a level.

    Args:
      exchange: What `client.exchange.get()` returned.
      symbol: The market, such as `SOL`.
      trigger: What to trade; its side must reduce the position.
      direction: Whether it waits for the price to rise `above` the level or fall `below` it.
      subaccount: 0 is the cross-margin account, others are isolated.

    Raises:
      ValueError: A price is off tick, or the market does not exist.
      AuthError: The client has no wallet.
    """
    market = find_market(exchange, symbol)
    trader = self._trader(subaccount)
    accounts = [
      *config_accounts(exchange),
      payer(self._signing_key),
      writable(trader),
      writable(exchange['keys']['perpAssetMap']),
      *index_accounts(exchange),
      *book_accounts(market),
      signer(self._signing_key),
      writable(stop_loss_account(trader, market['assetId'])),
      readonly(SYSTEM),
    ]
    data = (
      discriminator('place_stop_loss')
      + u64(ticks(market, trigger.trigger_price))
      + u64(ticks(market, trigger.execution_price))
      + u64(0)
      + side_byte(trigger.side)
      + choice_byte('direction', direction, DIRECTIONS)
      + choice_byte('kind', trigger.kind, KINDS)
    )
    return instruction(ETERNAL, accounts, data)

  def cancel_stop_loss(
    self, exchange: Exchange, symbol: str, *, direction: Direction, subaccount: int = 0
  ) -> Instruction:
    """Cancel the stop loss of a market in one direction.

    Raises:
      ValueError: The market does not exist.
      AuthError: The client has no wallet.
    """
    market = find_market(exchange, symbol)
    trader = self._trader(subaccount)
    accounts = [
      *config_accounts(exchange),
      writable(self._signing_key),
      readonly(trader),
      signer(self._signing_key),
      writable(stop_loss_account(trader, market['assetId'])),
      readonly(SYSTEM),
    ]
    data = discriminator('cancel_stop_loss') + choice_byte(
      'direction', direction, DIRECTIONS
    )
    return instruction(ETERNAL, accounts, data)
