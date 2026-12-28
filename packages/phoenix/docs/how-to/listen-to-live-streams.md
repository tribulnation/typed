# Listen To Live Streams

Ten WebSocket channels, all public except `notifications`. Leaving the `async with` block
unsubscribes.

## Order Book

```python
from typed_phoenix import Phoenix

async with Phoenix.new(public=True) as client:
  async with client.streams.l2_book('SOL') as books:
    async for book in books:
      print(book['bids'][0], book['asks'][0])
```

Each message is the whole book and replaces the one before.

## Fills

```python
from typed_phoenix import Phoenix

async with Phoenix.new(public=True) as client:
  async with client.streams.fills('SOL') as messages:
    async for message in messages:
      for fill in message['fills']:
        print(fill['timestamp'], fill['price'], fill['baseQty'])
```

Without a symbol, it has the fills of every market.

## Prices and Candles

```python
import asyncio
from typed_phoenix import Phoenix

async def stats(client: Phoenix):
  async with client.streams.market_stats_v2(['SOL', 'BTC']) as messages:
    async for message in messages:
      for market in message['stats']:
        print(market['symbol'], market['markPrice'], market['currentFundingRate'])

async def candles(client: Phoenix):
  async with client.streams.candles('SOL', timeframe='1m') as messages:
    async for message in messages:
      print(message['candle']['time'], message['candle']['close'])

async with Phoenix.new(public=True) as client:
  await asyncio.gather(stats(client), candles(client))
```

A candle replaces the earlier one with the same `time`. Phoenix accepts the timeframes `1s` and
`5s` but sent nothing for them when tried. `streams.all_mids` has the middle price of every market.

## An Account

`trader_state` follows any wallet's collateral, positions, orders and fills. It needs no key.

```python
from typed_phoenix import Phoenix

wallet = '...'

async with Phoenix.new(public=True) as client:
  async with client.streams.trader_state(wallet, trader_pda_index=0) as messages:
    async for message in messages:
      if message['messageType'] == 'snapshot':
        print('collateral', [account['collateral'] for account in message['subaccounts']])
      else:
        for account in message['deltas']:
          for fill in account.get('tradeHistory', []):
            print('fill', fill['market'], fill['size'], fill['price'])
          for order in account.get('orderHistory', []):
            print('order', order['market'], order['status'], order['price'])
```

The first message is a `snapshot` of everything; each `delta` has only what changed.
`streams.twap` does the same for running TWAP orders.

To know how your own transaction ended, use its
[receipt](sign-and-send-transactions.md) and not this stream.

## Markets and Collateral

- `streams.exchange(encoding='json')`: every market's configuration, then each change. Without
  `encoding='json'` the first message is compressed.
- `streams.spot_collateral_stats()`: the tokens accepted as collateral, their price and limits.

## Notifications

`streams.notifications(wallet)` needs a client whose key is that wallet's own. It has not been
seen to deliver a message yet: that takes a wallet with a Phoenix account.

## When a Connection Drops

Every stream on it raises `NetworkError`. The client does not reconnect by itself, because you
would miss messages without knowing. Subscribe again:

```python
import asyncio
from typed_phoenix import NetworkError, Phoenix

async with Phoenix.new(public=True) as client:
  while True:
    try:
      async with client.streams.l2_book('SOL') as books:
        async for book in books:
          print(book['slot'], book['bids'][0])
    except NetworkError as error:
      print('dropped:', error)
      await asyncio.sleep(1)
```

`l2_book`, `trader_state`, `twap` and `exchange` start again with the whole state. `fills` does
not: read what you missed with `exchange.fills`.
