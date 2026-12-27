# Fetch Market Data

Market data needs no API key: pass `public=True`.

## Spot

```python
from typed_gate import Gate

async with Gate.new(public=True) as client:
  pairs = await client.spot.currency_pairs()
  print(len(pairs), pairs[0])

  [ticker] = await client.spot.tickers(currency_pair='BTC_USDT')
  print(ticker['last'])

  book = await client.spot.order_book(currency_pair='BTC_USDT', limit=5)
  price, amount = book['bids'][0]
  print(price, amount)

  for trade in await client.spot.trades(currency_pair='BTC_USDT', limit=10):
    print(trade['side'], trade['price'], trade['amount'])
```

Without `currency_pair`, `tickers` returns every pair.

Above 100 levels a side, the spot `order_book` can be up to a minute old. For a deeper live book, use the `obu` stream: see [Listen To Live Streams](listen-to-live-streams.md).

## Perpetual Futures

`client.futures` has perpetuals. Each method takes the currency that they settle in: `settle='usdt'`, `'btc'` or `'usd1'`. Gate's EU site [does not offer them](../reference/products-and-coverage.md#gates-eu-site), but their market data is public.

```python
from typed_gate import Gate

async with Gate.new(public=True) as client:
  contract = await client.futures.contract('BTC_USDT', settle='usdt')
  print(contract['mark_price'], contract['funding_rate'])

  book = await client.futures.order_book(contract='BTC_USDT', settle='usdt', limit=5)
  best = book['bids'][0]
  print(best['p'], best['s'] * contract['quanto_multiplier'], 'BTC')
```

> **Sizes are in contracts, not in coins.** One contract is `quanto_multiplier` coins: 0.0001 BTC for `BTC_USDT`. Contracts of type `inverse`, such as `BTC_USD` settled in BTC, report a multiplier of 0: their size is not an amount of coins. This goes for order books, trades, orders and positions, in `client.futures`, `client.delivery` and their streams.

## Candles

```python
from datetime import datetime, timedelta, timezone

from typed_gate import Gate

async with Gate.new(public=True) as client:
  end = datetime(2026, 12, 1, tzinfo=timezone.utc)
  candles = await client.futures.candlesticks(
    contract='BTC_USDT',
    settle='usdt',
    interval='1h',
    from_=end - timedelta(days=7),
    to=end,
  )
  print(len(candles), candles[0])
```

For futures, use either `from_` and `to`, or `limit`: Gate refuses them together. For spot, a range of more than 1,000 candles is refused.

## Funding Rates

```python
from datetime import datetime, timezone

from typed_gate import Gate

async with Gate.new(public=True) as client:
  rates = await client.futures.funding_rate_history_paged(
    'BTC_USDT', settle='usdt', from_=datetime(2026, 12, 1, tzinfo=timezone.utc)
  )
  for rate in rates:
    print(rate['t'], rate['r'])
```

## Other Markets

The same kinds of methods are in `client.delivery` (dated futures), `client.options`, `client.tradfi.stock`, `client.tradfi.stock_options`, `client.tradfi.cfd` and `client.alpha`. The tickers of `client.crossex` need an API key; without one, use `client.streams.crossex`. To follow the market live, see [Listen To Live Streams](listen-to-live-streams.md).
