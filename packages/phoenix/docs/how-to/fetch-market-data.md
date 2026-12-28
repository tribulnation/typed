# Fetch Market Data

All of this is public, except `price_history`. Markets are named by their symbol, such as `SOL`.

## Markets

```python
from typed_phoenix import Phoenix

async with Phoenix.new(public=True) as client:
  for market in await client.exchange.markets():
    if market['marketStatus'] == 'active':
      print(market['symbol'], market['takerFee'], market['leverageTiers'][0]['maxLeverage'])
```

`exchange.market('SOL')` gives one market. `exchange.get()` gives all of them with the exchange's
addresses, which is what [placing an order](place-and-manage-orders.md) needs.
`isolatedOnly` markets can only be traded on isolated margin.

## Prices and Funding

```python
from typed_phoenix import Phoenix

async with Phoenix.new(public=True) as client:
  sol = await client.exchange.market_latest_stats('SOL')
  print(sol['mark_price'], sol['oracle_price'])
  print(sol['open_interest'], sol['day_volume_usd'])
  print(sol['current_funding_rate'], sol['annualized_funding_rate'])  # percent per hour, and per year

  everything = await client.exchange.latest_stats()
  past = await client.exchange.funding_rate_history('SOL', limit=24)
  for rate in past['rates']:
    print(rate['timestamp'], rate['fundingRatePercentage'])
```

`exchange.stats_history` has past prices, open interest and fees; `exchange.sampled_stats_history`
has only the first of each `timeframe`.
`exchange.price_history` has past mark and index prices with the best bid and ask, and needs a key.

## Order Book

```python
from typed_phoenix import Phoenix

async with Phoenix.new(public=True) as client:
  book = await client.exchange.orderbook('SOL')
  for price, size in book['bids'][:5]:
    print(price, size)
```

Prices are in USD and sizes in units of the asset, best price first.

## Candles

```python
from datetime import datetime, timedelta, timezone
from typed_phoenix import Phoenix

async with Phoenix.new(public=True) as client:
  now = datetime.now(timezone.utc)
  page = await client.exchange.candles_v2(
    symbol='SOL', timeframe='1h', from_=now - timedelta(days=1), to=now
  )
  for candle in page['bars']:
    print(candle['time'], candle['open'], candle['high'], candle['low'], candle['close'])
```

`timeframe` is `1s`, `5s`, `1m`, `5m`, `15m`, `30m`, `1h`, `4h` or `1d`. For a long range, use
`candles_v2_paged` ([Paginate Through Results](paginate-through-results.md)), or the
one-minute files of the [archive](download-the-archive.md).

## Recent Fills

```python
from typed_phoenix import Phoenix

async with Phoenix.new(public=True) as client:
  page = await client.exchange.fills(symbol='SOL', limit=20)
  for fill in page['data']:
    print(fill['timestamp'], fill['price'], fill['baseQty'])  # negative: the taker sold
```

## Trading Hours

Some markets, such as `GOLD`, follow an underlying market that closes:

```python
from typed_phoenix import Phoenix

async with Phoenix.new(public=True) as client:
  gold = await client.exchange.next_market_transition('GOLD')
  print(gold['currentState'], gold.get('utcNextTransition'))

  hours = await client.exchange.market_calendar('GOLD')
  print(hours['description'])
```

## Status

```python
from typed_phoenix import Phoenix

async with Phoenix.new(public=True) as client:
  status = await client.exchange.status()
  print(status['active'], status.get('withdrawalsAvailable'))
```
