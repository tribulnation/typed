# Fetch Market Data

Everything in `client.markets` is public. Symbols are case-sensitive: `BTC` and `kBONK` work,
`btc` and `KBONK` do not.

## Markets

```python
from typed_pacifica import Pacifica

async with Pacifica.new(public=True) as client:
  for market in await client.markets.info():
    print(
      market['symbol'],
      market['tick_size'],
      market['lot_size'],
      market['min_order_size'],
      market['max_leverage'],
    )
```

Order prices are multiples of `tick_size` and amounts are multiples of `lot_size`.
`min_order_size` and `max_order_size` are in USD.

## Prices And Funding

```python
from typed_pacifica import Pacifica

async with Pacifica.new(public=True) as client:
  for market in await client.markets.prices():
    print(market['symbol'], market['mark'], market['oracle'], market['mid'])
    print(market['funding'], market['next_funding'], market['open_interest'])

  rates = await client.markets.historical_funding(symbol='BTC', limit=24)
  for rate in rates['data']:
    print(rate['created_at'], rate['next_funding_rate'])
```

Funding is paid every hour. When the rate is positive, longs pay shorts. `open_interest` and
`volume_24h` count both sides of each trade.

## Order Book

```python
from typed_pacifica import Pacifica

async with Pacifica.new(public=True) as client:
  book = await client.markets.orderbook('BTC')
  bids, asks = book['l']
  for level in bids:
    print(level['p'], level['a'])
```

Pacifica returns the best 10 levels on each side. `agg_level=10` groups prices into steps of 10
ticks, to see deeper.

## Recent Trades

```python
from typed_pacifica import Pacifica

async with Pacifica.new(public=True) as client:
  trades = await client.markets.recent_trades('BTC')
  for trade in trades['data']:
    if trade['event_type'] == 'fulfill_taker':
      print(trade['created_at'], trade['side'], trade['price'], trade['amount'])
```

Each match appears twice, once for the taker and once for the maker, so filter by `event_type`
to count it once.

## Candles

```python
from datetime import datetime, timedelta, timezone
from typed_pacifica import Pacifica

async with Pacifica.new(public=True) as client:
  start = datetime.now(timezone.utc) - timedelta(days=1)
  candles = await client.markets.candles('BTC', interval='1h', start_time=start)
  for candle in candles:
    print(candle['t'], candle['o'], candle['h'], candle['l'], candle['c'], candle['v'])
```

Candles come oldest first. One call covers at most 4000 of them, and a longer range is refused.
Ask for longer histories in pieces. `mark_price_candles` takes the same parameters.

## Fees

```python
from typed_pacifica import Pacifica

async with Pacifica.new(public=True) as client:
  for level in await client.markets.fee_levels():
    print(level['level'], level['maker_fee_rate'], level['taker_fee_rate'])
```
