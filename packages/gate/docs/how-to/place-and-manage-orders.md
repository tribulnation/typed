# Place & Manage Orders

Orders need an API key with write permission for the product: see [API Keys Setup](../api-keys.md). To practice without real funds, create a testnet key and pass `testnet=True`. Gate's EU site [showed no testnet keys](../reference/products-and-coverage.md#gates-eu-site).

## Spot

```python
from decimal import Decimal

from typed_gate import Gate

async with Gate.new() as client:
  [ticker] = await client.spot.tickers(currency_pair='BTC_USDT')
  order = await client.spot.create_order(
    {
      'currency_pair': 'BTC_USDT',
      'side': 'buy',
      'amount': Decimal('0.001'),
      'price': (ticker['last'] * Decimal('0.98')).to_integral_value(),
      'time_in_force': 'poc',
      'text': 't-myorder1',
    }
  )
  print(order)
```

- `time_in_force` is `gtc` (the default), `ioc`, `fok`, or `poc` for post-only.
- `text` is your own identifier. It must start with `t-`.
- For a market order, pass `'type': 'market'`, a `time_in_force` of `ioc` or `fok`, and no price. The `amount` of a market **buy** is in the quote currency: USDT here.

## Futures

```python
from decimal import Decimal

from typed_gate import Gate

async with Gate.new() as client:
  contract = await client.futures.contract('BTC_USDT', settle='usdt')
  multiplier = contract['quanto_multiplier']
  size = (Decimal('0.01') / multiplier).to_integral_value()  # contracts in 0.01 BTC

  order = await client.futures.create_order(
    {
      'contract': 'BTC_USDT',
      'size': size,
      'price': (contract['mark_price'] * Decimal('0.98')).to_integral_value(),
      'tif': 'poc',
      'text': 't-myorder2',
    },
    settle='usdt',
  )
  print(order)
```

- **`size` is in contracts, not in coins**: divide by `quanto_multiplier`. Contracts of type `inverse`, such as `BTC_USD` settled in BTC, report a multiplier of 0 and cannot be converted this way.
- It is **positive to buy and negative to sell**.
- For a market order, pass `'price': '0'` and `'tif': 'ioc'`.
- Gate refuses a price too far from the mark price. The limit is the contract's `order_price_deviate`: 0.03 is 3%. Spot markets have `up_rate` and `down_rate`. The examples below use fixed prices, so replace them with current ones.
- `'reduce_only': True` never opens or grows a position.

## Query, Amend And Cancel

```python
from typed_gate import Gate

async with Gate.new() as client:
  print(await client.futures.order(order_id='t-myorder2', settle='usdt'))
  await client.futures.amend_order(order_id='t-myorder2', settle='usdt', price='41000')
  await client.futures.cancel_order(order_id='t-myorder2', settle='usdt')

  for order in await client.futures.orders_paged(status='open', settle='usdt'):
    print(order)
```

- An order is named by Gate's identifier or by your own `text`. After it ends, `text` stops working: at once for spot, and a minute after canceling for a futures order that was not filled. So keep Gate's identifier, `id`, too.
- The spot methods also need `currency_pair`.
- An empty identifier is refused before sending anything.

`cancel_orders` cancels all the open orders, of one market or of all.

## Batches Can Partly Fail

`create_batch_orders`, `amend_batch_orders` and `cancel_batch_orders` do **not** raise if only some orders fail. Check `succeeded` in every result:

```python
from typed_gate import Gate

async with Gate.new() as client:
  results = await client.futures.create_batch_orders(
    [
      {'contract': 'BTC_USDT', 'size': '1', 'price': price, 'tif': 'poc'}
      for price in ('40000', '39000')
    ],
    settle='usdt',
  )
  for result in results:
    print(result.get('succeeded'), result.get('message'))
```

## Over WebSocket

The main order methods of `client.spot`, `client.futures` and `client.crossex` take `transport='ws'`, which uses one open connection instead of an HTTP request. CrossEx orders are canceled over WebSocket with `client.crossex.cancel_order_ws`:

```python
from typed_gate import Gate

async with Gate.new() as client:
  order = await client.futures.create_order(
    {'contract': 'BTC_USDT', 'size': '1', 'price': '40000', 'tif': 'poc'},
    settle='usdt',
    transport='ws',
  )
  print(order)
```

The connection opens and logs in on the first request. According to Gate's documentation, two replies differ from those over HTTP:

- **`client.futures.cancel_batch_orders`**: an order that could not be canceled has a `message` and no `succeeded`. Treat a missing `succeeded` as a failure.
- **`client.spot.cancel_orders`**: the canceled orders have no `succeeded`.

To cancel in every market at once, use HTTP: over WebSocket, Gate asks for the market.

## Set A Deadline

With `x_gate_exptime`, Gate refuses a request that arrives after that time, instead of placing a late order:

```python
from datetime import datetime, timedelta, timezone

from typed_gate import Gate

async with Gate.new() as client:
  await client.futures.create_order(
    {'contract': 'BTC_USDT', 'size': '1', 'price': '40000', 'tif': 'poc'},
    settle='usdt',
    x_gate_exptime=datetime.now(timezone.utc) + timedelta(seconds=2),
  )
```

## Cancel If You Disconnect

```python
from typed_gate import Gate

async with Gate.new() as client:
  await client.futures.countdown_cancel_all(30, settle='usdt')  # repeat in time
  await client.futures.countdown_cancel_all(0, settle='usdt')  # stop the countdown
```

Gate cancels your open orders when the countdown, in seconds, ends. `client.spot` has the same method.

## If A Request Fails

An error does not always mean that there is no order. See [Was My Order Placed?](../reference/error-handling.md#was-my-order-placed).

## Not Tested Live

**No order has ever been placed with this client on a real or test account**, only against a simulated Gate server. Orders follow Gate's documentation. Start with a small amount.
