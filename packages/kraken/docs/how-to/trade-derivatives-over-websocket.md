# Trade Derivatives Over WebSocket

Kraken's unified WebSocket carries market data, account updates and orders for
perpetuals, dated futures and options. It replaces the older Futures WebSocket (`ws/v1`),
which Kraken shuts down on 1 March 2027.

- `client.futures_streams.market_data` is public.
- `client.futures_streams.private` and `client.futures_trading_ws` need a normal Kraken API
  key, the same one as Spot, with WebSocket turned on -- [API Keys Setup](../api-keys.md).

Kraken takes 25 requests per second on one of these connections. The client sends at most
20, so when you subscribe to many markets at once, the later ones start a little later.

## Order Books

```python
from typed_kraken import Kraken

async with Kraken.new(public=True) as client:
  async with client.futures_streams.market_data.book(['PF_XBTUSD'], depth=10) as stream:
    async for message in stream:
      book = message['data'][0]
      print(message['type'], book['bids'], book['asks'], book['checksum'])
```

The first message is a snapshot. Each `update` after it has only the levels that changed,
and a `qty` of `0` removes a level. Drop the levels beyond your depth after each update.

Pushes have no sequence number, so check your copy with the `checksum`: the CRC32 of the 10
best asks, best first, then the 10 best bids, each as its price and quantity without the dot
and the leading zeros. Prices and quantities are `Decimal`s with the digits Kraken sent, which
the checksum needs:

```python
from decimal import Decimal
from zlib import crc32

def checksum(asks: list[tuple[Decimal, Decimal]], bids: list[tuple[Decimal, Decimal]]) -> int:
  digits = ''.join(
    f'{number:f}'.replace('.', '').lstrip('0')
    for level in [*asks[:10], *bids[:10]]
    for number in level
  )
  return crc32(digits.encode())
```

If it differs, leave the `async with` block and subscribe again to get a new snapshot.

`market_data` also has `ticker`, `trade`, `ohlc`, `instrument` and `rfqs`. The `ticker` has no
index price: `client.futures.ticker(...)` gives it over REST.

## Fills And Positions

```python
from typed_kraken import Kraken

async with Kraken.new() as client:
  async with client.futures_streams.private.executions() as stream:
    async for message in stream:
      for event in message.get('data', []):
        if event['exec_type'] == 'trade':
          print(event['order_id'], event['last_qty'], event['last_price'], event.get('fees'))
```

`executions` has order updates and fills in one channel. `private` also has `positions`,
`margin`, `balances`, `level3`, `quotes` and `preferences`. Kraken currently refuses the
subscription to `ledgers`.

## Orders

```python
from decimal import Decimal
from typed_kraken import Kraken

async with Kraken.new() as client:
  orders = client.futures_trading_ws
  placed = await orders.add_order({
    'order_type': 'limit',
    'side': 'buy',
    'symbol': 'PF_XBTUSD',
    'order_qty': Decimal('0.0001'),
    'limit_price': Decimal(10000),
    'post_only': True,
  })
  order_id = placed.get('order_id')
  if order_id is not None:
    await orders.amend_order(order_id=order_id, limit_price=Decimal(10001))
    await orders.cancel_order(order_id=[order_id])
```

There are also `batch_add`, `batch_cancel`, `cancel_all`, and `cancel_all_orders_after`, which
cancels every order unless you call it again in time.

`cancel_order` returns the first reply only. To cancel several orders, use `batch_cancel`.
