# Place & Manage Orders

Orders need an API key with the `trade` permission. See
[Authenticated Setup](../authenticated-setup.md). `OndoPerps.new()` uses production and real funds, so
start with `OndoPerps.new(sandbox=True)`: see [how to fund it](../authenticated-setup.md#sandbox).

## Limit Orders

```python
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4
from typed_ondo_perps import OndoPerps

async with OndoPerps.new(sandbox=True) as client:
  order = await client.orders.create({
    'type': 'limit',
    'market': 'XAU-USD.P',
    'side': 'buy',
    'price': Decimal('3500'),
    'size': Decimal('0.01'),
    'postOnly': True,
    'clientOrderId': uuid4().hex,
    'rejectAfter': datetime.now(timezone.utc) + timedelta(seconds=5),
  })
  print(order['orderId'], order['status'], order['filledSize'])
```

- `price` is a multiple of the market's `quoteIncrement`, and `size` of its `baseIncrement`.
- `timeInForce` is `GTC` (the default) or `IOC`, which cancels at once what it cannot fill.
- `postOnly` refuses an order that would fill at once. It only goes with `GTC`.
- `rejectAfter`, at most 30 seconds ahead, refuses an order that reaches the book too late. It does
  not cancel an order already on the book.
- `reduceOnly` lets the order only reduce your position. While it rests, Ondo Perps shrinks or cancels
  it if the position gets smaller.

Set your own `clientOrderId` on every order, and never reuse one. It is how you
[find an order](../reference/error-handling.md#orders-with-an-unknown-outcome) whose reply was lost.
Wherever a call takes an order id, it also takes `client:` followed by yours.

## Market Orders

```python
from decimal import Decimal
from typed_ondo_perps import OndoPerps

async with OndoPerps.new(sandbox=True) as client:
  await client.orders.create({
    'type': 'market',
    'market': 'XAU-USD.P',
    'side': 'sell',
    'size': Decimal('0.01'),
    'reduceOnly': True,
  })
```

## Take Profit And Stop Loss

Attach them to an order, or set them on an open position:

```python
from decimal import Decimal
from typed_ondo_perps import OndoPerps

async with OndoPerps.new(sandbox=True) as client:
  await client.orders.create({
    'type': 'limit',
    'market': 'XAU-USD.P',
    'side': 'buy',
    'price': Decimal('3500'),
    'size': Decimal('0.01'),
    'takeProfit': {'triggerPrice': Decimal('4000')},
    'stopLoss': {'triggerPrice': Decimal('3300')},
  })
  await client.stop_orders.set(
    market='XAU-USD.P',
    position_direction='long',
    type='stopLoss',
    trigger_price=Decimal('3400'),
  )
```

Without `quantity`, `stop_orders.set` covers the whole position. Setting it again replaces it.
One attached to an order covers only the size of that order.

Keep the `orderId` that `stop_orders.set` returns: the sandbox ignores a `clientOrderId` given to a take
profit or stop loss. `stop_orders.list` leaves out the ones that close only part of a position, and
`orders.list` has them all.

Both trigger on the mark price and close at market. In a thin book they can close only part of the
position, and what is left of the stop is canceled: check the position afterwards. See
[how they work](https://docs.ondoperps.xyz/take-profit-and-stop-loss).

## Amend And Cancel

```python
from decimal import Decimal
from typed_ondo_perps import OndoPerps

async with OndoPerps.new(sandbox=True) as client:
  order = await client.orders.get('client:my-order')
  amended = await client.orders.amend(
    order['orderId'], price=Decimal('3490'), version=order.get('version', 0)
  )
  await client.orders.cancel(amended['orderId'])
  await client.orders.cancel_all('XAU-USD.P')
```

`version` counts an order's amends, and is `0` until the first one. If the order changed since, the
amend is refused with code `amend_version_mismatch`. A new price, or a larger size, loses the order's
place in the queue, and a price that crosses the book trades at once, unless the order was post-only. Ondo Perps does not allow amends on every account: `feature_disabled` means yours
cannot.

`cancel_all()` without a market cancels every resting perps order. It does not touch spot orders. The
stop loss and take profit of a position stay, and a running [TWAP](#twap-orders) goes on.

## Batches

A batch places up to 20 orders. Some can fail while others succeed, so check both lists:

```python
from decimal import Decimal
from uuid import uuid4
from typed_ondo_perps import OndoPerps

async with OndoPerps.new(sandbox=True) as client:
  batch = await client.orders.create_batch([
    {
      'type': 'limit',
      'market': 'XAU-USD.P',
      'side': 'buy',
      'price': Decimal(price),
      'size': Decimal('0.01'),
      'clientOrderId': uuid4().hex,
    }
    for price in ('3500', '3490')
  ])
  for order in batch['addedOrders'] or []:
    print('placed', order['orderId'])
  for failed in batch['failedOrders'] or []:
    print('not placed', failed['order'].get('clientOrderId'), failed['errorCode'])
```

An `errorCode` of `unknown_outcome` means the order may exist: look it up by its `clientOrderId` before
you place it again.

`client.orders.cancel_batch([...])` cancels several orders by id in the same way.

## TWAP Orders

`client.twap_orders.create` splits a large order into smaller ones over time. Times are in seconds:

```python
from decimal import Decimal
from typed_ondo_perps import OndoPerps

async with OndoPerps.new(sandbox=True) as client:
  await client.twap_orders.create(
    'XAU-USD.P', side='buy', size=Decimal('1'), running_time=1800, frequency=30
  )
  for twap in await client.twap_orders.running():
    await client.twap_orders.cancel(twap['twapId'])
```

`max_price` and `min_price` limit what it pays. Stop it with `twap_orders.cancel`, and cancel the
orders it already placed yourself.

## Spot Orders

Spot orders are in `client.spot.trading` and spend the balance of the spot wallet:

```python
from decimal import Decimal
from typed_ondo_perps import OndoPerps

async with OndoPerps.new(sandbox=True) as client:
  await client.spot.trading.place({
    'type': 'limit',
    'market': 'SPY-USDC',
    'side': 'buy',
    'price': Decimal('500'),
    'size': Decimal('0.02'),
  })
  await client.spot.trading.cancel_all('SPY-USDC')
```

If an order is refused with a message that asks for the delayed path, send it with `place_delayed`.

### Shares, Not Tokens

Spot stocks and funds are priced, sized and held in shares. What you deposit or withdraw is a token,
such as `SNDKon`, and one token can be more than one share: 8 for `SNDK` and 1.0118 for `SPY` in
December 2026. The number changes, for example when a dividend is reinvested:

```python
from typed_ondo_perps import OndoPerps

async with OndoPerps.new(public=True) as client:
  markets = await client.markets.list()
  for token in markets['tokenConfig']:
    if token['ledgerUnit'] == 'shares':
      print(token['id'], token.get('custodiedAs'), token.get('sharesMultiplier'))
```

## Leverage

```python
from typed_ondo_perps import OndoPerps

async with OndoPerps.new(sandbox=True) as client:
  await client.positions.set_leverage('XAU-USD.P', leverage='5')
```

It applies to the open position in that market too.

## Dead Man's Switch

Ondo Perps can cancel your open perps orders if it stops hearing from your program for 30 seconds:

```python
import asyncio
from typed_ondo_perps import OndoPerps

async def wait_for_drop(switch):
  async for _ in switch:  # it sends nothing, and raises when the connection drops
    pass

async with OndoPerps.new(sandbox=True) as client:
  try:
    async with client.streams.private.cancel_all_after(30) as switch:
      dropped = asyncio.create_task(wait_for_drop(switch))
      while not dropped.done():
        ...  # trade, one step at a time
        await asyncio.sleep(1)
      await dropped  # raises NetworkError
  finally:
    await client.orders.cancel_all()
```

- **It covers** a program that is killed, and a lost connection. The client pings every 5 seconds while
  it is connected, which holds the switch back. Set it to 10 seconds or more.
- **It does not cover** an exception. That leaves the block, which turns the switch off, so cancel your
  orders yourself, as above. Nor does it notice a program that is stuck but still connected.
- **It fires once.** After a lost connection, orders you place are not protected until you subscribe
  again. That is why the example watches for the drop.
- **There is one per account** for perps: subscribing from a second program moves it there. Spot has its own in `client.streams.spot_private`.
