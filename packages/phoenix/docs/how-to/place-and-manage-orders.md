# Place & Manage Orders

You need an [account with collateral](open-an-account.md). These methods only build instructions:
save, send and follow each one as in
[Sign & Send Transactions](sign-and-send-transactions.md).

Prices are in USDC per unit and sizes in units of the asset, both `Decimal`. One that does not
fall on the market's tick or lot raises `ValueError`; none is rounded.
[Numbers & Units](../reference/numbers.md) shows how to round.

## Market Order

**Always pass `price`.** Without it, a market order accepts any price, however bad. It is the
worst price you would take:

```python
from decimal import ROUND_CEILING, Decimal
from typed_phoenix import Phoenix

async with Phoenix.new() as client:
  exchange = await client.exchange.get()
  best = await client.contract.views.bbo(exchange, 'SOL')
  assert best.ask is not None
  worst = (best.ask * Decimal('1.005')).quantize(Decimal('0.01'), ROUND_CEILING)

  buy = client.contract.orders.place_market(
    exchange, 'SOL', side='bid', size=Decimal('0.1'), price=worst
  )
  signed = await client.transactions.sign(buy)
```

`bid` buys and `ask` sells. What does not trade at `price` or better is dropped. `min_size` makes
the transaction fail unless at least that much trades.

## Limit Order

```python
from decimal import Decimal
from typed_phoenix import Phoenix

async with Phoenix.new() as client:
  exchange = await client.exchange.get()
  order = client.contract.orders.place_limit(
    exchange, 'SOL', side='bid', price=Decimal('55.00'), size=Decimal('0.1'), post_only='reject'
  )
  signed = await client.transactions.sign(order)
```

- `post_only='reject'` makes the transaction fail if the order would trade at once: `sign` raises
  `ApiError` with the code `OrderPostOnlyCross`. If the price moves after you sign, that code is in
  `receipt.error`.
- `post_only='slide'` moves such an order to the best price that rests.
- Without `post_only`, it trades what it can and the rest stays in the book.
- `reduce_only=True` can only make the position smaller. With no position to reduce, `sign`
  raises `ApiError` with the code `OrderReduceOnlyViolation`, or `OrderReduceOnlyIncreaseExposure`
  for a market order.
- `client_id` is a number of your own, which the events repeat.
- `last_valid_slot` makes it expire. A Solana slot is about 0.4 seconds.
- `place_multi_limit` places several resting orders in one instruction. One that would trade is
  left out, with an `OrderRejected`, and the others are placed.

## Read What Happened

The transaction can succeed and the order still not be placed. The receipt tells, with a group of
events for each instruction:

```python
from typed_phoenix import OrderPlaced, OrderRejected, OrderResidualDiscarded, Receipt, TradeSummary
from typed_phoenix.core.instructions import trader_account

def report(receipt: Receipt, wallet: str):
  if receipt.error is not None:
    print('failed:', receipt.error)
    return
  mine = {trader_account(wallet, subaccount) for subaccount in range(256)}
  events = [
    event for group in receipt.events for event in group
    if not isinstance(event, TradeSummary) or event.trader in mine
  ]
  for event in events:
    if isinstance(event, OrderPlaced):
      print('rests', event.size, 'at', event.price, 'number', event.sequence)
    elif isinstance(event, TradeSummary):
      print('traded', event.size, 'for', event.quote, 'USDC; position now', event.position)
    elif isinstance(event, OrderRejected | OrderResidualDiscarded):
      print('not placed:', event.size, event.reason)
  if not any(isinstance(event, OrderPlaced | TradeSummary) for event in events):
    print('nothing placed, nothing traded')
```

`wallet` is the one that owns the account: `client.credentials.authority`. `trader_account` gives
the address of its cross-margin account, `0`, or of an isolated one.

A `TradeSummary` can belong to another trader, whose resting orders your transaction happened to
match: its `trader` is not one of yours. Nothing at all tells of a market order that found nothing
at its `price`, or of an order past its `last_valid_slot`. So take an order as placed only if its
instruction has an `OrderPlaced` or a `TradeSummary` of your own.

## Cancel

An order is identified by its price and sequence number, from `OrderPlaced` or from
`trader.state`:

```python
from typed_phoenix import Phoenix

async with Phoenix.new() as client:
  wallet = client.credentials.authority
  assert wallet is not None
  exchange = await client.exchange.get()
  state = await client.trader.state(wallet)
  orders = [
    (order['priceUsd'], order['orderSequenceNumber'])
    for account in state['snapshot']['subaccounts'] if account['subaccountIndex'] == 0
    for market in account.get('orders', []) if market['symbol'] == 'SOL'
    for order in market['orders'] if not order.get('isConditionalOrder')
  ]
  for start in range(0, len(orders), 30):
    some = client.contract.orders.cancel(exchange, 'SOL', orders[start:start + 30])
    signed = await client.transactions.sign(some)  # then send each one
```

Do not take the number from a history: for a buy, `orders_v2`, `order_history` and `trades_v2` give
`2**64 - 1` minus this one, and a cancel with it succeeds and cancels nothing.

Cancelling an order that is no longer there succeeds and does nothing. Only an `OrderReduced` in
the receipt proves that it was cancelled.

A Solana transaction holds about 35 cancels, fewer beside other instructions, and `sign` refuses
a larger one: hence the groups of 30. To clear a market at once, use `cancel_all`.

- `cancel_all`: every order in one market, but not the conditional ones.
- `cancel_all_with_conditionals`: those too. It fails without a
  [conditional orders account](place-conditional-and-twap-orders.md).
- `cancel_up_to`: one side from the best price, up to a `count` or a `price`.

There is no edit. Put a cancel and a new order in one transaction, or place with
`cancel_existing=True`, which first cancels all your orders in the market. Either way, if the new
order fails, such as with `OrderPostOnlyCross`, the old ones stay.

## Close a Position

Trade the other way with `reduce_only=True`, so that it cannot open the opposite position:

```python
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from typed_phoenix import Phoenix

async with Phoenix.new() as client:
  exchange = await client.exchange.get()
  position = await client.contract.views.margin_for_asset(exchange, 'SOL')
  best = await client.contract.views.bbo(exchange, 'SOL')
  assert best.bid is not None and best.ask is not None
  if position.size == 0:
    raise SystemExit('There is no position')
  elif position.size > 0:  # long: sell it
    side = 'ask'
    worst = (best.bid * Decimal('0.995')).quantize(Decimal('0.01'), ROUND_FLOOR)
  else:  # short: buy it back
    side = 'bid'
    worst = (best.ask * Decimal('1.005')).quantize(Decimal('0.01'), ROUND_CEILING)
  close = client.contract.orders.place_market(
    exchange, 'SOL', side=side, size=abs(position.size), price=worst, reduce_only=True
  )
  signed = await client.transactions.sign(close)
```

## Isolated Margin

An isolated position has collateral of its own, in a subaccount from `1` up. Markets with
`isolatedOnly` need it. Phoenix's API can choose the subaccount, fund it and place the order:

```python
from decimal import Decimal
from typed_phoenix import Phoenix

async with Phoenix.new() as client:
  wallet = client.credentials.authority
  assert wallet is not None
  order = await client.trader.build_isolated_limit_order({
    'authority': wallet, 'symbol': 'SOL', 'side': 'bid',
    'price': Decimal('55.00'), 'quantity': Decimal('0.1'),
    'transferAmount': 5_000_000,  # 5 USDC from cross margin, in millionths
  })
  signed = await client.transactions.sign(order)
```

Unlike `contract`, the API rounds a price or size that does not fit. Its market order,
`build_isolated_market_order`, takes the worst price as `maxPriceInTicks`; without it, Phoenix
uses about 2% from the market.
To do it by hand, see [Manage Collateral](manage-collateral.md#isolated-accounts) and pass
`subaccount=1` to any order.
