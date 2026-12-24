# Fetch Market Data

Market data is public: create the client with `public=True`. USDT-M perpetuals (`client.swap`),
Coin-M perpetuals (`client.cswap`) and spot (`client.spot`) each have a `market` section.

Symbols are `BTC-USDT` on USDT-M perpetuals and spot, and `BTC-USD` on Coin-M perpetuals.

## Contracts And Symbols

Check the precision and the minimum size before you place an order:

```python
from typed_bingx import BingX

async with BingX.new(public=True) as client:
  for contract in await client.swap.market.contracts('BTC-USDT'):
    print(contract['pricePrecision'], contract['quantityPrecision'])
    print(contract['tradeMinQuantity'], contract['tradeMinUSDT'])

  spot = await client.spot.market.symbols('BTC-USDT')
  for pair in spot['symbols'] or []:
    print(pair['tickSize'], pair['stepSize'], pair['minNotional'])
```

Without a symbol, both return all of them. For Coin-M, use `client.cswap.market.contracts`.

## Order Book

Each level is a price and a size:

```python
from typed_bingx import BingX

async with BingX.new(public=True) as client:
  book = await client.swap.market.depth('BTC-USDT', limit=5)
  bid, bid_size = book['bids'][0]
  ask, ask_size = book['asks'][0]
  print(bid, ask)

  spot = await client.spot.market.depth('BTC-USDT', limit=5)
  print(spot['bids'][0], spot['asks'][-1])  # the best ask is the last one
```

**On spot and Coin-M, asks come from the highest price to the lowest**, so the best one is last.
On USDT-M perpetuals it is first. Coin-M sizes are in contracts, not in coin.

## Candles

Candles come newest first, and the first one can still be open:

```python
from datetime import datetime, timedelta, timezone

from typed_bingx import BingX

async with BingX.new(public=True) as client:
  candles = await client.swap.market.klines(
    'BTC-USDT',
    interval='1h',
    start_time=datetime.now(timezone.utc) - timedelta(days=1),
  )
  print(candles[0]['time'], candles[0]['close'])

  spot = await client.spot.market.klines('BTC-USDT', interval='1h', limit=10)
  open_time, open_, high, low, close, *_ = spot[0]
  print(open_time, close)
```

On perpetuals a candle is a dict, and on spot a tuple. How far back they go depends on the
interval. For long ranges, see [Paginate Through Results](paginate-through-results.md).

## Tickers

`book_ticker` has the best bid and ask, and `ticker` the statistics of the last 24 hours:

```python
from typed_bingx import BingX

async with BingX.new(public=True) as client:
  best = (await client.swap.market.book_ticker('BTC-USDT'))['book_ticker']
  print(best['bid_price'], best['ask_price'])

  for ticker in await client.spot.market.ticker('BTC-USDT'):
    print(ticker['lastPrice'], ticker['volume'])
```

Without a symbol, `ticker` returns all of them. On USDT-M perpetuals it returns a single ticker
with a symbol, and a list without one.

## Recent Trades

```python
from typed_bingx import BingX

async with BingX.new(public=True) as client:
  for trade in await client.swap.market.trades('BTC-USDT', limit=20):
    print(trade['time'], trade['price'], trade['qty'])
```

`client.spot.market.trades` does the same for spot. Coin-M only has trades as a
[stream](listen-to-live-streams.md).

## Funding And Open Interest

```python
from typed_bingx import BingX

async with BingX.new(public=True) as client:
  for funding in await client.swap.market.funding_rate('BTC-USDT', limit=10) or []:
    print(funding['fundingTime'], funding['fundingRate'])

  for mark in await client.cswap.market.premium_index('BTC-USD'):
    print(mark['markPrice'], mark['lastFundingRate'], mark['nextFundingTime'])

  print(await client.swap.market.open_interest('BTC-USDT'))
```

## Closed Markets

BingX has USDT-M contracts on stocks, indices, commodities and currencies. While their market is
closed, most calls for them raise a `BadRequest` with code `109415`.
