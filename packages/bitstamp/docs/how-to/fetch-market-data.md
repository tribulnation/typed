# Fetch Market Data

Public market data for spot markets and perpetual futures. No credentials needed: create
the client with `public=True`.

## Markets

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new(public=True) as client:
  markets = await client.market.markets()
  for market in markets:
    if market['trading'] == 'Enabled':
      print(market['market_symbol'], market['market_type'], market['minimum_order_value'])
```

Each market has two names, and each method says which one it takes:

- `market_symbol`, such as `btcusd` or `btcusd-perp`. The calls on this page that need a
  market take it.
- `name`, such as `BTC/USD` or `BTC/USD-PERP`. Many `client.derivatives` methods take it.

Check a market before you place an order in it:

- `base_decimals` and `counter_decimals`: decimals of an amount and of a price.
- `minimum_order_value`: smallest order, in counter currency.
- `minimum_order_amount`, `maximum_order_amount` and `max_leverage`: only for perpetuals.

`client.market.currencies()` lists the currencies and their networks.

## Tickers

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new(public=True) as client:
  ticker = await client.market.ticker('btcusd')
  print(ticker['bid'], ticker['ask'], ticker['last'])

  tickers = await client.market.tickers()
  print(len(tickers))
```

`ticker` returns one market and `tickers` returns all of them. An unknown market in `ticker`
raises a `ValidationError`, because Bitstamp answers with every ticker.

The ticker of a perpetual also has `mark_price`, `index_price` and `open_interest`:

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new(public=True) as client:
  ticker = await client.market.ticker('btcusd-perp')
  print(ticker.get('mark_price'), ticker.get('open_interest'))
```

## Order Book

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new(public=True) as client:
  book = await client.market.order_book('btcusd')
  for row in book.get('bids', [])[:5]:
    print(row[0], row[1])  # price, amount
```

`bids` start with the highest price and `asks` with the lowest. A side without orders is left out, so
read it with `.get`. `group` sets what each row is:

- `1`, the default: a price and the total amount at that price.
- `0`: a price and the amount of a single order.
- `2`: the same as `0`, plus the order ID.

There is no depth parameter. The whole book comes back, which can be thousands of rows. For
the best 100 levels, use the [order book stream](listen-to-live-streams.md).

## Candles

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new(public=True) as client:
  reply = await client.market.ohlc('btcusd', step=3600, limit=24)
  for candle in reply['data']['ohlc']:
    print(candle['timestamp'], candle['open'], candle['close'], candle['volume'])
```

- `step` is the length of a candle in seconds, from `60` (one minute) to `259200` (three days).
- `limit` is at most 1,000.
- `start` and `end` take a `datetime`. With both, Bitstamp ignores `start`, so earlier candles
  can come back.
- The last candle is still in progress. Pass `exclude_current_candle=True` to leave it out.

For a longer range, see [Paginate Through Results](paginate-through-results.md).

## Recent Trades

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new(public=True) as client:
  trades = await client.market.transactions('btcusd', time='minute')
  for trade in trades:
    print(trade['date'], trade['price'], trade['amount'])
```

`time` is `minute`, `hour` (the default) or `day`. Trades come newest first.

## Funding Rates

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new(public=True) as client:
  current = await client.market.funding_rate('btcusd-perp')
  print(current['funding_rate'], current['next_funding_time'])

  past = await client.market.funding_rate_history('btcusd-perp', limit=10)
  for rate in past['funding_rate_history']:
    print(rate['timestamp'], rate['funding_rate'])
```

Only for perpetuals. Rates are fractions: `0.0001` is 0.01%.

A positive rate is expected to mean that longs pay shorts. This is inferred from public data, where
the rate tends to follow the perpetual's premium over spot. Bitstamp's API does not say who pays, and it
has not been confirmed on an account.

## Margin Tiers

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new(public=True) as client:
  for market in await client.derivatives.margin_tiers():
    if market['market'] == 'BTC/USD-PERP':
      for tier in market['tiers']:
        print(tier['size_limit_low'], tier['max_leverage'], tier['maintenance_margin_rate'])
```

The larger a position, the lower its maximum leverage.
