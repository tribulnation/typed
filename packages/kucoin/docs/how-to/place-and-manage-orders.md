# Place & Manage Orders

Spot trading goes through the high-frequency (`hf`) order book, which matches through a
dedicated engine with lower latency than the plain order book. These calls need a key
with `Trade` permission — see [API Keys Setup](../api-keys.md).

## Place a Limit Order

```python
from decimal import Decimal
from typed_kucoin import KuCoin

async with KuCoin.new() as client:
  result = await client.spot.orders_hf.add({
    'symbol': 'BTC-USDT',
    'type': 'limit',
    'side': 'buy',
    'price': Decimal('10000'),
    'size': Decimal('0.0001'),
  })
  print(result['orderId'])
```

A market order takes `size` (base currency) or `funds` (quote currency) instead of
`price`:

```python
from decimal import Decimal
from typed_kucoin import KuCoin

async with KuCoin.new() as client:
  result = await client.spot.orders_hf.add({
    'symbol': 'BTC-USDT', 'type': 'market', 'side': 'buy', 'funds': Decimal('10'),
  })
```

## Query an Order

```python
from typed_kucoin import KuCoin

async with KuCoin.new() as client:
  order = await client.spot.orders_hf.get_by_order_id(order_id='order-id', symbol='BTC-USDT')
  print(order['id'], order['active'])
```

## List Open Orders

```python
from typed_kucoin import KuCoin

async with KuCoin.new() as client:
  open_orders = await client.spot.orders_hf.get_open_orders(symbol='BTC-USDT')
  for order in open_orders or []:
    print(order['id'], order['side'], order['price'])
```

## Cancel an Order

```python
from typed_kucoin import KuCoin

async with KuCoin.new() as client:
  cancelled = await client.spot.orders_hf.cancel_by_order_id(
    order_id='order-id', symbol='BTC-USDT',
  )
  print(cancelled['orderId'])
```

Cancellation is a request, not a guarantee — confirm with `get_by_order_id` or the
private order WebSocket topic (see [Listen To Streams](listen-to-streams.md)).

## Cancel All Orders

```python
from typed_kucoin import KuCoin

async with KuCoin.new() as client:
  result = await client.spot.orders_hf.cancel_all()
  print(result['succeedSymbols'], result['failedSymbols'])
```

## Stop and OCO Orders

`spot.stop_orders` and `spot.oco_orders` expose the same add/get/cancel shape for
stop-loss and one-cancels-the-other orders. `margin.orders_hf` and `futures.orders`
expose the equivalent surface for Margin and Futures.

## Place and Cancel Over WebSocket

KuCoin also takes orders over one persistent WebSocket (`wss://wsapi.kucoin.com`), which
skips the per-request HTTP round trip. It shares the REST order quota. Unified Trading
Accounts use `streams.uta_trade`; Classic accounts use `streams.trade_ws`. The connection
opens and logs in on the first call, and later calls reuse it, including concurrent ones.

```python
from decimal import Decimal
from typed_kucoin import KuCoin

async with KuCoin.new() as client:
  trade = client.streams.uta_trade
  reply = await trade.order({
    'tradeType': 'FUTURES',
    'symbol': 'XBTUSDTM',
    'side': 'BUY',
    'orderType': 'LIMIT',
    'size': Decimal('1'),
    'sizeUnit': 'UNIT',
    'price': Decimal('63310'),
    'postOnly': True,
  })
  order_id = reply['data']['orderId']
  print(order_id, reply['outTime'] - reply['inTime'])  # time inside KuCoin's gateway

  await trade.amend(symbol='XBTUSDTM', order_id=order_id, new_price=Decimal('63300'))
  await trade.cancel('FUTURES', symbol='XBTUSDTM', order_id=order_id)
```

Each call returns the whole reply frame: `data` holds what the REST endpoint would return,
`inTime`/`outTime` are when KuCoin's gateway received the request and answered (nanosecond
precision), and `userRateLimit` is the quota left. A rejected request raises the same
exceptions, with the same KuCoin codes, as REST. If the connection drops or no reply
arrives in time after a request was sent, the call raises `NetworkError` and the order's
state is unknown: check it with REST or the order channel before retrying.
