# Place Conditional & TWAP Orders

These methods build instructions. Save, send and follow each one as in
[Sign & Send Transactions](sign-and-send-transactions.md).

## Protect a Position

A conditional order waits for the mark price to reach a level, then trades. It can have a trigger
`above` the price, one `below`, or both. For a long position, a take profit and a stop loss:

```python
from decimal import Decimal
from typed_phoenix import Phoenix, Trigger

async with Phoenix.new() as client:
  exchange = await client.exchange.get()
  build = client.contract.conditionals
  take_profit = Trigger(side='ask', trigger_price=Decimal(80), execution_price=Decimal(79))
  stop_loss = Trigger(side='ask', trigger_price=Decimal(50), execution_price=Decimal(45))
  signed = await client.transactions.sign([
    build.create_account(exchange),  # only the first time
    build.place(exchange, 'SOL', above=take_profit, below=stop_loss, percent=100),
  ])
```

- `side` is the side of the order it sends: `ask` closes a long, `bid` closes a short.
- `execution_price` is the worst price it accepts. If the market jumps past it, the order does not
  trade and **the position stays open**, so leave room in a stop loss.
- `percent` is the share of the position to close. Pass `size` instead for a fixed amount.
- `kind='limit'` in a `Trigger` leaves in the book what did not trade. By default it is dropped.
- `create_account` makes room for conditional orders. It costs a deposit in SOL, once for each
  subaccount: 0.03 SOL on a local copy of Phoenix.

## Protect an Order

```python
from decimal import Decimal
from typed_phoenix import Phoenix, Trigger

async with Phoenix.new() as client:
  exchange = await client.exchange.get()
  build = client.contract.conditionals
  stop_loss = Trigger(side='ask', trigger_price=Decimal(50), execution_price=Decimal(45))
  order = build.place_limit(
    exchange, 'SOL', side='bid', price=Decimal('55.00'), size=Decimal('0.1'), below=stop_loss
  )
  signed = await client.transactions.sign(order)
```

The stop loss covers what the order fills. `attach` does the same for an order that already rests.
Both need the account that `create_account` makes.

## Cancel One

`ConditionalPlaced` in the receipt has the `index` that cancels it:

```python
from typed_phoenix import ConditionalPlaced, Phoenix, Receipt

async def cancel_conditionals(client: Phoenix, receipt: Receipt):
  exchange = await client.exchange.get()
  placed = [
    event for group in receipt.events for event in group if isinstance(event, ConditionalPlaced)
  ]
  indexes = {event.index for event in placed if event.index is not None}
  if not indexes:
    print('nothing to cancel:', receipt.error)
    return
  return await client.transactions.sign([
    client.contract.conditionals.cancel(exchange, 'SOL', index) for index in indexes
  ])
```

Pass `above=False` or `below=False` to keep one of the two triggers. Cancelling one that is not
there succeeds too: only `ConditionalCancelled` in the receipt proves it.

## The Older Stop Loss

`place_stop_loss` needs no `create_account`. There is one for each market and direction, and it always
closes the whole position:

```python
from decimal import Decimal
from typed_phoenix import Phoenix, Trigger

async with Phoenix.new() as client:
  exchange = await client.exchange.get()
  stop = Trigger(side='ask', trigger_price=Decimal(50), execution_price=Decimal(45))
  signed = await client.transactions.sign(
    client.contract.conditionals.place_stop_loss(exchange, 'SOL', stop, direction='below')
  )
```

`cancel_stop_loss(exchange, 'SOL', direction='below')` removes it.

## Split an Order Over Time

A TWAP order sends `count` market orders of `size` each, one every `interval` slots. The first
goes at once; a service of Phoenix sends the others when they are due.

```python
from decimal import Decimal
from typed_phoenix import Phoenix

async with Phoenix.new() as client:
  exchange = await client.exchange.get()
  twap = client.contract.twap
  signed = await client.transactions.sign([
    *twap.enable(),  # only the first time
    twap.create_account(exchange, 'SOL'),  # once for each market
    twap.place(
      exchange, 'SOL', side='bid', size=Decimal('0.1'), count=10,
      interval=150,          # slots: about a minute
      max_slippage_bps=50,   # 0.5% from the best price
      max_price=Decimal(65),
    ),
  ])
```

`enable` lets Phoenix's TWAP program place market orders for the wallet, and only the wallet's
own key can sign it.

- `client.trader.twap_orders(wallet)` lists the running ones, and `client.streams.twap` follows them.
- `twap.cancel(exchange, 'SOL')` stops it. What it traded stays traded.
- `twap.close_account(exchange, 'SOL')` returns the SOL deposit once none is running.

There can be one TWAP order at a time for each market and subaccount.
