# Listen To Live Streams

GMX streams market data over one WebSocket, on Arbitrum. It is public: there is no channel for
your own orders or positions, so [poll those](fetch-account-data.md).

| Method | Pushes | On the testnet |
| - | - | - |
| `prices()` | Every token's oracle price | Yes |
| `book(market)` | The market's book | No |
| `trades(market)` | The market's fills | No |
| `market_candles(market, period=...)` | The market's current `1h` or `1d` candle, with volume | No |
| `candles(symbol, period=...)` | A token's current price candle, `1m` to `1d` | Yes |

On Avalanche and MegaETH every stream raises `LogicError`. `market` is the checksummed market
token address; `symbol` is a token's, such as `ETH`.

## Prices and Book

```python
from typed_gmx import GMX

market = '0x70d95587d40A2caf56bd97485aB3Eec10Bee6336'  # ETH/USD [WETH-USDC]

async with GMX.new(public=True) as client:
  async with client.streams.book(market) as books:
    async for frame in books:
      bids, asks = frame['data']['bids'], frame['data']['asks']
      if bids and asks:
        print(frame['seq'], bids[0], asks[0])
```

Every frame is the whole state, not a change. A slow reader gets only the newest one, so `seq` can
jump. Book prices are plain `Decimal`; `prices()` has integers with 30 decimals, by token address:

```python
from typed_gmx import GMX

weth = '0x82aF49447D8a07e3bd95BD0d56f35241523fBab1'

async with GMX.new(public=True) as client:
  async with client.streams.prices() as frames:
    async for frame in frames:
      print(frame['serverTs'], frame['data'][weth]['maxPrice'] / 10**30)
```

## Fills

```python
from typed_gmx import GMX

market = '0x70d95587d40A2caf56bd97485aB3Eec10Bee6336'

async with GMX.new(public=True) as client:
  seen = set[str]()
  async with client.streams.trades(market) as frames:
    async for frame in frames:
      for trade in frame['data']['trades']:
        if trade['id'] not in seen:
          seen.add(trade['id'])
          print(trade['ts'], trade['side'], trade['size'], trade['price'], trade['type'])
```

The first frame is a `snapshot` of the recent fills: at most 50, from the last 10 minutes. Then come
new ones, usually within 11 seconds of their block. A fill can arrive late or again, and a new
snapshot can come at any time, so tell fills apart by `id`.

## Candles

```python
from typed_gmx import GMX

async with GMX.new(public=True) as client:
  async with client.streams.candles('ETH', period='1m') as frames:
    async for frame in frames:
      candle = frame['data']
      print(candle['timestamp'], candle['close'])
```

Each frame replaces the candle with the same `timestamp`. For about a minute after a candle closes,
it can still come between frames of the new one.

## Reconnect

GMX closes every connection after 12 to 18 minutes. The open streams then raise `NetworkError`, and
the client does not subscribe again by itself. A new subscription opens a new connection:

```python
import asyncio
from typed_gmx import GMX, NetworkError

market = '0x70d95587d40A2caf56bd97485aB3Eec10Bee6336'

async with GMX.new(public=True) as client:
  while True:
    try:
      async with client.streams.trades(market) as frames:
        async for frame in frames:
          print(frame['type'], len(frame['data']['trades']))
    except NetworkError:
      await asyncio.sleep(1)  # then subscribe again
```

The books and prices of the next connection start whole. Fills made while you were away are in its
first snapshot only if they are among the recent ones: for a longer gap, read `api.trades.search`.

## Limits

One client uses one connection for all its streams, and subscribing twice to a channel while it is
open raises `RuntimeError`. GMX allows 64 market channels and 10 price or symbol channels per
connection; one more raises `RateLimited`. The client sends at most 15 subscriptions per 10
seconds, so a longer list takes a while to start.

See GMX's [stream guide](https://docs.gmx.io/docs/api/websocket-stream/).
