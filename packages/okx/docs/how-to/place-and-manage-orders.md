# Place & Manage Orders

Orders need an API key with the Trade permission: see [API Keys Setup](../api-keys.md). To practice without real funds, create a demo key and pass `demo=True`.

## Place An Order

```python
from decimal import Decimal

from typed_okx import OKX
from typed_okx.trade.schemas import OrderRequest

order: OrderRequest = {
  'instId': 'BTC-USDT',
  'tdMode': 'cash',
  'side': 'buy',
  'ordType': 'post_only',
  'px': Decimal('40000'),
  'sz': Decimal('0.001'),
  'clOrdId': 'myorder1',
}

async with OKX.new() as client:
  results = await client.trade.place_order(order)
  print(results[0]['ordId'])
```

- `tdMode` is `cash` for spot, and `cross` or `isolated` with margin.
- `sz` is in base currency for spot, and in contracts for derivatives. In a spot or margin market **buy** it is in quote currency. For spot, `'tgtCcy': 'base_ccy'` changes that.
- Success means that OKX accepted the order, not that it was filled. A refused order raises.

## Query, Amend And Cancel

```python
from typed_okx import OKX

async with OKX.new() as client:
  order = (await client.trade.order(inst_id='BTC-USDT', cl_ord_id='myorder1'))[0]
  print(order['state'], order['accFillSz'], order['avgPx'])

  order_id = order['ordId']
  await client.trade.amend_order(
    {'instId': 'BTC-USDT', 'ordId': order_id, 'newPx': '41000'}
  )
  await client.trade.cancel_order({'instId': 'BTC-USDT', 'ordId': order_id})
```

The reply to an amendment or cancellation only means that OKX accepted the request. Query the order to see the result.

## Open Orders

```python
from typed_okx import OKX

async with OKX.new() as client:
  for order in await client.trade.orders_pending_paged('SPOT'):
    print(order['ordId'], order['instId'], order['side'], order['px'], order['sz'])
```

`orders_pending_paged` walks all of them, and `orders_pending` returns one page of at most 100. To cancel them all, pass their identifiers to `cancel_orders`, at most 20 per call.

## Batches Can Partly Fail

`place_orders`, `amend_orders` and `cancel_orders` take up to 20 orders. If only some fail, the call **does not raise**, because the others went through. Check the `sCode` of every result:

```python
from typed_okx import OKX
from typed_okx.trade.schemas import OrderRequest

orders: list[OrderRequest] = [
  {
    'instId': 'BTC-USDT',
    'tdMode': 'cash',
    'side': 'buy',
    'ordType': 'post_only',
    'px': price,
    'sz': '0.001',
  }
  for price in ('40000', '39000')
]

async with OKX.new() as client:
  for result in await client.trade.place_orders(orders):
    if result['sCode'] == '0':
      print('accepted', result['ordId'])
    else:
      print('not accepted', result['sCode'], result['sMsg'])
```

Not every code means that the order does not exist. After [some of them](../reference/error-handling.md#was-my-order-placed), look for it before sending it again.

If every order fails, the call raises. See [Error Handling](../reference/error-handling.md).

## Set A Deadline

With `exp_time`, OKX refuses the request if it would process it after that time, instead of placing a late order:

```python
from datetime import datetime, timedelta, timezone

from typed_okx import OKX
from typed_okx.trade.schemas import OrderRequest

order: OrderRequest = {
  'instId': 'BTC-USDT',
  'tdMode': 'cash',
  'side': 'buy',
  'ordType': 'post_only',
  'px': '40000',
  'sz': '0.001',
}

async with OKX.new() as client:
  deadline = datetime.now(timezone.utc) + timedelta(seconds=2)
  await client.trade.place_order(order, exp_time=deadline)
```

It works for placing and amending, single or batch, over HTTP and WebSocket. A late request raises `ApiError` with code `50036` or `50037`. OKX compares it with its own clock, so keep yours in sync.

## Over WebSocket

`client.trade.ws` has the same six operations over one open connection. There, an instrument is named by its numeric `instIdCode` instead of `instId`:

```python
from typed_okx import OKX
from typed_okx.trade.ws.schemas import WsOrderRequest

async with OKX.new() as client:
  instruments = await client.account.instruments('SPOT', inst_id='BTC-USDT')
  code = instruments[0]['instIdCode']
  assert code is not None
  order: WsOrderRequest = {
    'instIdCode': code,
    'tdMode': 'cash',
    'side': 'buy',
    'ordType': 'post_only',
    'px': '40000',
    'sz': '0.001',
  }
  placed = await client.trade.ws.place_order(order)
  await client.trade.ws.cancel_order({'instIdCode': code, 'ordId': placed[0]['ordId']})
```

Read the code from the API rather than storing it: it can differ between production and demo, and change if an instrument is relisted. Attached take profit and stop loss orders (`attachAlgoOrds`) only work over HTTP.

## Take Profit, Stop Loss And Triggers

```python
from typed_okx import OKX

async with OKX.new() as client:
  placed = await client.trade.algo.place_order(
    {
      'instId': 'BTC-USDT',
      'tdMode': 'cash',
      'side': 'sell',
      'sz': '0.001',
      'ordType': 'oco',
      'tpTriggerPx': '150000',
      'tpOrdPx': '-1',
      'slTriggerPx': '60000',
      'slOrdPx': '-1',
    }
  )
  await client.trade.algo.cancel_orders(
    [{'instId': 'BTC-USDT', 'algoId': placed[0]['algoId']}]
  )
```

A price of `-1` means market price.

## Cancel If You Disconnect

```python
from typed_okx import OKX

async with OKX.new() as client:
  await client.trade.cancel_all_after('30')  # repeat before it runs out
  await client.trade.cancel_all_after('0')  # stop the countdown
```

OKX cancels all your open orders when the countdown ends, except spread orders, which have `client.spread.cancel_all_after`.

## Not Tested Live

Placing, amending and canceling were tested with small spot orders, placing and canceling also with one X-Perp contract, and trigger, `oco` and trailing stop orders were placed but never triggered. These follow OKX's documentation only:

- orders in margin pairs, swaps, dated futures, options and event contracts, and `close_position`
- attached orders, and `chase`, `twap` and `smart_iceberg` orders
- `mass_cancel`, which needs market maker protection
- `easy_convert`, `one_click_repay` and `order_precheck`
