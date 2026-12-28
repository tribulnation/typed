# Fetch Market Data

Everything here is public. Symbols name the kind of market: `SOL_USDC` is spot, `SOL_USDC_PERP` a
perpetual future and `AAPL.US_USDC` a stock.

## Markets

```python
from typed_backpack import Backpack

async with Backpack.new(public=True) as client:
  for market in await client.markets.list(['SPOT', 'PERP']):
    filters = market['filters']
    print(
      market['symbol'],
      filters['price']['tickSize'],
      filters['quantity']['stepSize'],
      filters['quantity']['minQuantity'],
    )
```

Order prices are multiples of `tickSize` and quantities are multiples of `stepSize`.

## Order Book

```python
from typed_backpack import Backpack

async with Backpack.new(public=True) as client:
  book = await client.markets.depth('SOL_USDC_PERP', limit='5')
  best_bid, best_ask = book['bids'][-1], book['asks'][0]
  print(best_bid, best_ask)
```

Both sides are sorted from the lowest price, so the best bid is the **last** one.

## Tickers And Trades

```python
from typed_backpack import Backpack

async with Backpack.new(public=True) as client:
  for ticker in await client.markets.tickers():
    print(ticker['symbol'], ticker['lastPrice'], ticker['quoteVolume'])

  for trade in await client.trades.recent('SOL_USDC_PERP', limit=10):
    print(trade['timestamp'], trade['price'], trade['quantity'], trade['isBuyerMaker'])
```

`markets.ticker` returns one market, or `None` when it has no statistics.

## Candles

```python
from datetime import datetime, timedelta, timezone
from typed_backpack import Backpack

async with Backpack.new(public=True) as client:
  start = datetime.now(timezone.utc) - timedelta(days=1)
  candles = await client.markets.klines(
    'SOL_USDC_PERP', interval='1h', start_time=start
  )
  for candle in candles:
    print(candle['start'], candle.get('close'), candle['volume'])
```

Candles come oldest first. Backpack refuses a range that is too wide, over 2000 candles, so ask
for longer histories in pieces. An interval without trades repeats the last price, with `trades` 0.

## Funding And Open Interest

```python
from typed_backpack import Backpack

async with Backpack.new(public=True) as client:
  for mark in await client.futures.mark_prices('SOL_USDC_PERP'):
    print(mark['markPrice'], mark.get('fundingRate'), mark.get('nextFundingTimestamp'))

  rates = await client.futures.funding_interval_rates('SOL_USDC_PERP', limit=24)
  for rate in rates:
    print(rate['intervalEndTimestamp'], rate['fundingRate'])
```

## Stocks

```python
from typed_backpack import Backpack

async with Backpack.new(public=True) as client:
  quote = await client.stocks.indicative_quote('AAPL', side='Bid', quantity='1')
  print(quote)
  for action in await client.stocks.corporate_actions('AAPL'):
    print(action['kind'], action.get('exDate'), action.get('payDate'))
```

`stocks.market_sessions` and `stocks.market_holidays` give the trading hours.
