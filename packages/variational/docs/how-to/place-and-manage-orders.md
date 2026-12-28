# Place & Manage Orders

Orders need an [API key](../api-keys.md) with the `trade` scope. The examples use testnet: without `environment`, they would trade on mainnet.

## Place An Order

```python
from decimal import Decimal
from uuid import uuid4
from typed_variational import Variational

async with Variational.new(environment='testnet') as client:
  reply = await client.orders.place({
    'type': 'limit',
    'symbol': 'BTC-PERP',
    'side': 'buy',
    'size': Decimal('0.01'),
    'price': Decimal('40000'),
    'trigger_by': 'mark',
    'max_slippage': Decimal('0.01'),
    'client_order_id': str(uuid4()),
  })
  order = reply['placed'][0]
  print(order['order_id'], order['status'])
```

- `market` orders fill whole at once, or are rejected. They take no `price` or `trigger_by`.
- `limit` orders wait until the price reaches theirs. They then fill, or are rejected.
- `take_profit` and `stop_loss` orders close a position you have. Their `size` can be `'position'`, for all of it.

`max_slippage` is how far from the mark price the order may fill, as a fraction: `0.01` is 1%.

## See Whether It Filled

A reply means the order was accepted. It can still be rejected, for example for lack of margin, so read it again:

```python
from typed_variational import Variational

async with Variational.new(environment='testnet') as client:
  order = await client.orders.get('your_order_id')
  if order['status'] == 'filled':
    print(order.get('fill_price'))
  elif order['status'] == 'rejected':
    print(order.get('reason'))
```

To find it by your own id, use `client.orders.list(client_order_id=...)`: it returns that one order, whatever its status.

## Add A Take Profit & Stop Loss

```python
from decimal import Decimal
from typed_variational import Variational

async with Variational.new(environment='testnet') as client:
  reply = await client.orders.place({
    'type': 'market',
    'symbol': 'BTC-PERP',
    'side': 'buy',
    'size': Decimal('0.01'),
    'max_slippage': Decimal('0.01'),
    'client_order_id': 'my-bot:0002',
    'take_profit': {
      'trigger_price': Decimal('60000'),
      'trigger_by': 'mark',
      'max_slippage': None,
    },
    'stop_loss': {
      'trigger_price': Decimal('40000'),
      'trigger_by': 'mark',
      'max_slippage': None,
    },
  })
  order, take_profit, stop_loss = reply['placed']
```

Either all are accepted or none.

## List Waiting Orders

```python
from typed_variational import Variational

async with Variational.new(environment='testnet') as client:
  orders = (await client.orders.list(symbol='BTC-PERP'))['results']
```

`client.orders.history()` also has the finished ones.

## Cancel

```python
from typed_variational import Variational

async with Variational.new(environment='testnet') as client:
  await client.orders.cancel({'client_order_id': 'your_client_order_id'})
  await client.orders.cancel({'order_id': 'your_order_id'})

  await client.orders.cancel_batch({'symbol': 'BTC-PERP'})
  await client.orders.cancel_batch({'all': True})
```

An order that is already being executed cannot be cancelled. `cancel_batch` leaves it out, but still cancels its take profit and stop loss: **if it then fills, the position has no stop loss.** Check `client.account.positions()` afterwards.

## Retry Safely

After some errors, you cannot tell whether an order was placed. With a `client_order_id`, you can place the same order again: Variational accepts each id only once. See [Error Handling](../reference/error-handling.md#orders-with-an-unknown-outcome).
