# Fetch Market Data

Perpetual markets are named like `XAU-USD.P` and spot markets like `SPY-USDC`. Perps are in
`client.market_data` and spot in `client.spot.market_data`.

## Markets

```python
from typed_ondo_perps import OndoPerps

async with OndoPerps.new(public=True) as client:
  markets = await client.markets.list()
  for market in markets['perps']['tradingPairs']:
    print(market['market'], market['baseIncrement'], market['quoteIncrement'])
  for pair in markets['spot']['tradingPairs'] or []:
    print(pair['market'], pair['baseIncrement'], pair['quoteIncrement'])
```

Order sizes are multiples of `baseIncrement` and prices are multiples of `quoteIncrement`. On spot,
stocks and funds are priced [in shares, not tokens](place-and-manage-orders.md#shares-not-tokens).

## Prices And Funding

```python
from typed_ondo_perps import OndoPerps

async with OndoPerps.new(public=True) as client:
  for contract in await client.market_data.contracts():
    print(contract['market'], contract['lastPrice'], contract['fundingRate'])

  marks = await client.funding_rate.mark_prices()
  print(marks['XAU-USD.P']['price'])

  rates = await client.funding_rate.history(market='XAU-USD.P', limit=24)
  for rate in rates['result']:
    print(rate)

  for ticker in await client.spot.market_data.tickers():
    print(ticker['market'], ticker['bid'], ticker['ask'])
```

## Order Book

```python
from typed_ondo_perps import OndoPerps

async with OndoPerps.new(public=True) as client:
  book = await client.market_data.depth('XAU-USD.P', depth=10)
  for price, size in book['bids']:
    print(price, size)
```

To follow a book, use a [stream](listen-to-live-streams.md) instead of asking again and again.

## Recent Trades

```python
from typed_ondo_perps import OndoPerps

async with OndoPerps.new(public=True) as client:
  trades = await client.market_data.trades(market='XAU-USD.P', limit=50)
  for trade in trades['result']:
    print(trade['time'], trade['price'], trade['size'])
```

## Candles

Candles need an [API key](../authenticated-setup.md), of any permission:

```python
from datetime import datetime, timedelta, timezone
from typed_ondo_perps import OndoPerps

async with OndoPerps.new() as client:
  now = datetime.now(timezone.utc)
  candles = await client.market_data.candles(
    market='XAU-USD.P', resolution='60', from_=now - timedelta(days=1), to=now
  )
  for candle in candles:
    print(candle['startTime'], candle['open'], candle['high'], candle['low'], candle['close'])
```

`resolution` is a number of minutes, such as `1`, `5`, `15`, `60` or `240`, or `1D` or `1W`.
