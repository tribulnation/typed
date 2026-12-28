"""Placing and cancelling orders."""

from typing_extensions import Sequence, overload
from decimal import Decimal

from ..core.events import Side
from ..core.instructions import (
  ETERNAL,
  Instruction,
  conditional_orders_account,
  discriminator,
  instruction,
  option,
  permission_account,
  u8,
  u32,
  u64,
  u128,
  vector,
  writable,
)
from .exchange import Builder, Exchange, Market, find_market, lots, ticks
from .packets import (
  POST_ONLYS,
  PostOnly,
  SelfTrade,
  choice_byte,
  limit_packet,
  market_packet,
  price_bytes,
  side_byte,
  slot_bytes,
)


def level_bytes(
  market: Market, level: tuple[Decimal, Decimal], *, last_valid_slot: int | None
) -> bytes:
  """An encoded price and size."""
  price, size = level
  order = u64(ticks(market, price)) + u64(lots(market, size))
  return order + slot_bytes(last_valid_slot)


class Orders(Builder):
  """Builds the instructions that place and cancel orders."""

  def place_limit(
    self,
    exchange: Exchange,
    symbol: str,
    *,
    side: Side,
    price: Decimal,
    size: Decimal,
    post_only: PostOnly | None = None,
    reduce_only: bool = False,
    self_trade: SelfTrade = 'abort',
    client_id: int = 0,
    last_valid_slot: int | None = None,
    cancel_existing: bool = False,
    subaccount: int = 0,
  ) -> Instruction:
    """Place an order that trades what it can and rests with what is left. When the price is
    too far from the market to rest, the receipt has an `OrderResidualDiscarded`.

    Args:
      exchange: What `client.exchange.get()` returned.
      symbol: The market, such as `SOL`.
      side: `bid` to buy, `ask` to sell.
      price: In USDC per unit, on a tick.
      size: In units of the asset, a whole number of lots.
      post_only: Never trade at once: what to do instead when it would. By default it may.
        `reject` fails the whole transaction, with any cancel in it.
      reduce_only: Only reduce the position.
      self_trade: What to do when it would trade with one of your own orders. A post-only
        order never does.
      client_id: Any number of your own, below 2**128. The events repeat it.
      last_valid_slot: The last slot it is valid in. By default it does not expire.
        Later, the transaction succeeds but places nothing, without an `OrderRejected`.
      cancel_existing: First cancel all your orders in the market.
      subaccount: 0 is the cross-margin account, others are isolated.

    Raises:
      ValueError: The price is off tick, the size off lot, the slot is not positive, or the
        market does not exist.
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
    accounts = self._order_accounts(exchange, market, subaccount=subaccount)
    return instruction(ETERNAL, accounts, discriminator('place_limit_order') + packet)

  def place_market(
    self,
    exchange: Exchange,
    symbol: str,
    *,
    side: Side,
    size: Decimal,
    price: Decimal | None = None,
    min_size: Decimal | None = None,
    reduce_only: bool = False,
    self_trade: SelfTrade = 'abort',
    client_id: int = 0,
    last_valid_slot: int | None = None,
    cancel_existing: bool = False,
    subaccount: int = 0,
  ) -> Instruction:
    """Place an order that trades at once. Without a `price` it accepts any price, however
    bad: always pass the worst one you would take. What does not trade is dropped.

    Args:
      exchange: What `client.exchange.get()` returned.
      symbol: The market, such as `SOL`.
      side: `bid` to buy, `ask` to sell.
      size: In units of the asset, a whole number of lots.
      price: The worst price to accept, on a tick. By default, any.
      min_size: Fail unless at least this trades. By default, any or none.
      reduce_only: Only reduce the position.
      self_trade: What to do when it would trade with one of your own orders.
      client_id: Any number of your own, below 2**128. The events repeat it.
      last_valid_slot: The last slot it is valid in. By default it does not expire.
        Later, the transaction succeeds but places nothing, without an `OrderRejected`.
      cancel_existing: First cancel all your orders in the market.
      subaccount: 0 is the cross-margin account, others are isolated.

    Raises:
      ValueError: The price is off tick, a size off lot, the slot is not positive, or the
        market does not exist.
      AuthError: The client has no wallet.
    """
    market = find_market(exchange, symbol)
    packet = market_packet(
      market,
      side=side,
      size=size,
      price=price,
      min_size=min_size,
      reduce_only=reduce_only,
      self_trade=self_trade,
      client_id=client_id,
      last_valid_slot=last_valid_slot,
      cancel_existing=cancel_existing,
    )
    accounts = self._order_accounts(exchange, market, subaccount=subaccount)
    return instruction(ETERNAL, accounts, discriminator('place_market_order') + packet)

  def place_market_delegated(
    self,
    exchange: Exchange,
    symbol: str,
    *,
    side: Side,
    size: Decimal,
    price: Decimal | None = None,
    min_size: Decimal | None = None,
    reduce_only: bool = False,
    self_trade: SelfTrade = 'abort',
    client_id: int = 0,
    last_valid_slot: int | None = None,
    cancel_existing: bool = False,
    subaccount: int = 0,
  ) -> Instruction:
    """`place_market`, signed by a key that the wallet gave a permission, instead of by its
    position authority. The arguments are the same. No method here gives a key of your own that
    permission: to let one trade, use `accounts.delegate` and `place_market`."""
    placed = self.place_market(
      exchange,
      symbol,
      side=side,
      size=size,
      price=price,
      min_size=min_size,
      reduce_only=reduce_only,
      self_trade=self_trade,
      client_id=client_id,
      last_valid_slot=last_valid_slot,
      cancel_existing=cancel_existing,
      subaccount=subaccount,
    )
    accounts = placed['keys']
    permission = writable(permission_account(self._owner, self._signing_key))
    return instruction(
      ETERNAL,
      [*accounts[:4], permission, *accounts[4:]],
      discriminator('place_market_order_delegated') + bytes(placed['data'][8:]),
    )

  def place_multi_limit(
    self,
    exchange: Exchange,
    symbol: str,
    *,
    bids: Sequence[tuple[Decimal, Decimal]] = (),
    asks: Sequence[tuple[Decimal, Decimal]] = (),
    post_only: PostOnly = 'reject',
    client_id: int = 0,
    last_valid_slot: int | None = None,
    subaccount: int = 0,
  ) -> Instruction:
    """Place several orders that only rest.

    Args:
      exchange: What `client.exchange.get()` returned.
      symbol: The market, such as `SOL`.
      bids: The price and size of each order to buy.
      asks: The price and size of each order to sell.
      post_only: What to do with one that would trade. `reject` leaves out only that one,
        with an `OrderRejected` in the receipt.
      client_id: Any number of your own, below 2**128, for all of them.
      last_valid_slot: The last slot they are valid in. By default they do not expire.
        Later, the transaction succeeds but places nothing, without an `OrderRejected`.
      subaccount: 0 is the cross-margin account, others are isolated.

    Raises:
      ValueError: There are none, a price is off tick, a size off lot, the slot is not
        positive, or the market does not exist.
      AuthError: The client has no wallet.
    """
    if not bids and not asks:
      raise ValueError('There are no orders to place')
    market = find_market(exchange, symbol)
    data = (
      discriminator('place_multi_limit_order')
      + vector([level_bytes(market, x, last_valid_slot=last_valid_slot) for x in bids])
      + vector([level_bytes(market, x, last_valid_slot=last_valid_slot) for x in asks])
      + option(u128(client_id) if client_id else None)
      + choice_byte('post_only', post_only, POST_ONLYS)
    )
    accounts = self._order_accounts(exchange, market, subaccount=subaccount)
    return instruction(ETERNAL, accounts, data)

  def cancel(
    self,
    exchange: Exchange,
    symbol: str,
    orders: Sequence[tuple[Decimal, int]],
    *,
    subaccount: int = 0,
  ) -> Instruction:
    """Cancel some orders. One that is not there is skipped: only `OrderReduced` in the
    receipt proves that it was cancelled.

    Args:
      exchange: What `client.exchange.get()` returned.
      symbol: The market, such as `SOL`.
      orders: The price and sequence number of each, as `OrderPlaced` and `trader.state`
        have them. The histories number a buy in another way, which cancels nothing. A
        transaction holds about 35, fewer beside other instructions; `sign` refuses more.
      subaccount: 0 is the cross-margin account, others are isolated.

    Raises:
      ValueError: There are none or too many, a price is off tick, or the market does not
        exist.
      AuthError: The client has no wallet.
    """
    if not 1 <= len(orders) <= 100:
      raise ValueError(f'Between 1 and 100 orders can be cancelled, not {len(orders)}')
    market = find_market(exchange, symbol)
    ids = [
      u32(0) + u64(ticks(market, price)) + u64(sequence) for price, sequence in orders
    ]
    accounts = self._order_accounts(exchange, market, subaccount=subaccount)
    return instruction(
      ETERNAL, accounts, discriminator('cancel_orders_by_id') + vector(ids)
    )

  def cancel_all(
    self, exchange: Exchange, symbol: str, *, subaccount: int = 0
  ) -> Instruction:
    """Cancel all the orders in a market, but not the conditional ones.

    Raises:
      ValueError: The market does not exist.
      AuthError: The client has no wallet.
    """
    market = find_market(exchange, symbol)
    accounts = self._order_accounts(exchange, market, subaccount=subaccount)
    return instruction(ETERNAL, accounts, discriminator('cancel_all'))

  def cancel_all_with_conditionals(
    self, exchange: Exchange, symbol: str, *, subaccount: int = 0
  ) -> Instruction:
    """Cancel all the orders in a market, and the conditional ones too. The account must have
    room for conditional orders: see `conditionals.create_account`.

    Raises:
      ValueError: The market does not exist.
      AuthError: The client has no wallet.
    """
    market = find_market(exchange, symbol)
    conditionals = conditional_orders_account(self._trader(subaccount))
    return instruction(
      ETERNAL,
      [
        *self._order_accounts(exchange, market, subaccount=subaccount),
        writable(conditionals),
      ],
      discriminator('cancel_all_plus_conditional'),
    )

  @overload
  def cancel_up_to(
    self,
    exchange: Exchange,
    symbol: str,
    *,
    side: Side,
    count: int,
    price: Decimal | None = None,
    subaccount: int = 0,
  ) -> Instruction: ...
  @overload
  def cancel_up_to(
    self,
    exchange: Exchange,
    symbol: str,
    *,
    side: Side,
    count: int | None = None,
    price: Decimal,
    subaccount: int = 0,
  ) -> Instruction: ...
  def cancel_up_to(
    self,
    exchange: Exchange,
    symbol: str,
    *,
    side: Side,
    count: int | None = None,
    price: Decimal | None = None,
    subaccount: int = 0,
  ) -> Instruction:
    """Cancel the orders of one side from the best price, up to a `count`, a `price` or
    whichever comes first.

    Args:
      exchange: What `client.exchange.get()` returned.
      symbol: The market, such as `SOL`.
      side: Which orders.
      count: How many at most.
      price: The last price to cancel.
      subaccount: 0 is the cross-margin account, others are isolated.

    Raises:
      ValueError: There is no `count` or `price`, the count is not positive, the price is off
        tick, or the market does not exist.
      AuthError: The client has no wallet.
    """
    if count is None and price is None:
      raise ValueError('Give a `count` or a `price`')
    if count is not None and count < 1:
      raise ValueError(f'The count must be positive, not {count}')
    market = find_market(exchange, symbol)
    data = (
      discriminator('cancel_up_to')
      + side_byte(side)
      + option(None if count is None else u64(count))
      + price_bytes(market, price)
    )
    accounts = self._order_accounts(exchange, market, subaccount=subaccount)
    return instruction(ETERNAL, accounts, data)
