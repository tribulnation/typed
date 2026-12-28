# Place & Manage Orders

Orders need an [API key](../api-keys.md) and use real funds: Backpack has no testnet, so start
with small orders.

## Limit Orders

```python
from decimal import Decimal
from typed_backpack import Backpack

async with Backpack.new() as client:
  order = await client.order.execute(
    {
      'orderType': 'Limit',
      'side': 'Bid',
      'symbol': 'SOL_USDC_PERP',
      'price': Decimal('50'),
      'quantity': Decimal('0.1'),
      'postOnly': True,
      'clientId': 1001,
    }
  )
  print(order['id'], order['status'])
```

`side` is `Bid` to buy and `Ask` to sell. Set your own `clientId`, a 32-bit number, to
[find an order](../reference/error-handling.md#orders-with-an-unknown-outcome) whose reply was lost.
`reduceOnly` keeps an order from opening a position. Backpack refuses one that is larger than the
position, instead of cutting it down.

## Market Orders

Give `quantity` in the base asset, or `quoteQuantity` in the quote asset:

```python
from decimal import Decimal
from typed_backpack import Backpack

async with Backpack.new() as client:
  await client.order.execute(
    {
      'orderType': 'Market',
      'side': 'Bid',
      'symbol': 'SOL_USDC',
      'quoteQuantity': Decimal('10'),
    }
  )
```

## Take Profit, Stop Loss And Trigger Orders

```python
from decimal import Decimal
from typed_backpack import Backpack

async with Backpack.new() as client:
  await client.order.execute(
    {
      'orderType': 'Limit',
      'side': 'Bid',
      'symbol': 'SOL_USDC_PERP',
      'price': Decimal('50'),
      'quantity': Decimal('0.1'),
      'takeProfitTriggerPrice': Decimal('60'),
      'stopLossTriggerPrice': Decimal('45'),
    }
  )
  await client.order.execute(
    {
      'orderType': 'Market',
      'side': 'Ask',
      'symbol': 'SOL_USDC_PERP',
      'triggerPrice': Decimal('45'),
      'triggerBy': 'MarkPrice',
      'triggerQuantity': '0.1',
      'reduceOnly': True,
    }
  )
```

## Check And Cancel

```python
from typed_backpack import Backpack

async with Backpack.new() as client:
  for order in await client.order.open_orders(symbol='SOL_USDC_PERP'):
    print(order['id'], order['side'], order['executedQuantity'])

  order = await client.order.get({'clientId': 1001, 'symbol': 'SOL_USDC_PERP'})
  await client.order.cancel({'orderId': order['id'], 'symbol': 'SOL_USDC_PERP'})
  await client.order.cancel_open_orders('SOL_USDC_PERP')
```

`order.get` finds open orders only; ended ones are in `order.history`. A cancel returns the order, or
`None` when Backpack accepted the request but has not run it yet. Cancelling an order that already
ended raises `BadRequest`.

`cancel_open_orders()` without a symbol cancels the orders of **every** market.

## Batches

A batch takes up to 50 orders. If one is malformed none is placed, but after that each succeeds or
fails on its own, so check every result:

```python
from decimal import Decimal
from typed_backpack import Backpack

async with Backpack.new() as client:
  results = await client.order.execute_batch(
    [
      {
        'orderType': 'Limit',
        'side': 'Bid',
        'symbol': 'SOL_USDC_PERP',
        'price': price,
        'quantity': Decimal('0.1'),
      }
      for price in (Decimal('49'), Decimal('48'))
    ]
  )
  for result in results:
    if result['operation'] == 'Err':
      print(result['code'], result['message'])
```
