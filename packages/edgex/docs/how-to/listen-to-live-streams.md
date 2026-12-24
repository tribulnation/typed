# Listen To Live Streams

`client.streams` pushes market data without keys, and your account with them.

## Prices And Trades

```python
from typed_edgex import EdgeX

async with EdgeX.new(public=True) as client:
  async with client.streams.trades('30000001') as stream:
    async for message in stream:
      for trade in message['data']:
        print(trade['time'], trade['price'], trade['size'], trade['isBuyerMaker'])
```

The first message has `dataType` `Snapshot` and holds the latest trades. The later ones are
`changed` and hold the new ones. The same pattern covers `ticker('30000001')`, `tickers()` for
every contract once a second, `funding_rate('30000001')` and
`kline('30000001', price_type='LAST_PRICE', interval='MINUTE_1')`.

## Order Book

The book starts with a snapshot, then sends the prices whose size changed. A size of `0` removes
the price. If an update does not start where the last message ended, one was missed: subscribe
again.

```python
from decimal import Decimal
from typed_edgex import EdgeX

async with EdgeX.new(public=True) as client:
  bids: dict[Decimal, Decimal] = {}
  asks: dict[Decimal, Decimal] = {}
  version = 0
  async with client.streams.depth('30000001', level=15) as stream:
    async for message in stream:
      [update] = message['data']
      if message['dataType'] == 'changed' and update['startVersion'] != version:
        break  # missed a message: subscribe again
      version = update['endVersion']
      for side, levels in ((bids, update['bids']), (asks, update['asks'])):
        for level in levels:
          if level['size'] == 0:
            side.pop(level['price'], None)
          else:
            side[level['price']] = level['size']
      print(max(bids), min(asks))
```

## Account Updates

The account stream needs the API key, secret and passphrase, but no private key. Every new
stream starts with a `Snapshot` of settings, balances, positions and active orders. Then come the
changes, with only the records each event touched.

```python
from typed_edgex import EdgeX

async with EdgeX.new() as client:
  async with client.streams.account() as stream:
    async for message in stream:
      records = message['data']
      if message['event'] == 'Snapshot':
        print('starting from', len(records.get('order', [])), 'active orders')
      for order in records.get('order', []):
        print(order['id'], order['status'], order.get('cumFillSize'))
      for fill in records.get('orderFillTransaction', []):
        print(fill['orderId'], fill['fillPrice'], fill['fillSize'])
```

Other events include `ORDER_UPDATE`, `DEPOSIT_UPDATE`, `WITHDRAW_UPDATE`, `TRANSFER_OUT_UPDATE`
and `FUNDING_SETTLEMENT`.

## When The Connection Drops

A dropped connection ends its streams with `NetworkError`, and nothing resubscribes for you. All
public streams share one connection, so they end together. Subscribe again yourself:

```python
import asyncio
from typed_edgex import EdgeX, NetworkError

async with EdgeX.new(public=True) as client:
  while True:
    try:
      async with client.streams.ticker('30000001') as stream:
        async for message in stream:
          print(message['data'][0]['lastPrice'])
    except NetworkError:
      await asyncio.sleep(1)
```

The new stream starts with a new snapshot. Replace what you held with it. On the account stream,
changes made while you were away show in the snapshot's state, but their events are not sent
again: read missed fills with `client.order.fills(...)`.

## One Stream Per Channel

A client can hold one stream per channel at a time, and one account stream. Opening the same one
twice raises `RuntimeError`, so share the messages inside your program.
