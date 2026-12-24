# Fetch Market Data

Market data is public, so no API key is needed.

Most methods return a list, even for a single result. Numbers are `Decimal`, and one that does not apply is an empty string: see [Numbers & Empty Values](../reference/numbers-and-empty-values.md).

## Instruments

```python
from typed_okx import OKX

async with OKX.new(public=True) as client:
  for instrument in await client.public.instruments('SPOT'):
    print(instrument['instId'], instrument['tickSz'], instrument['minSz'])
```

The types are `SPOT`, `MARGIN`, `SWAP` (perpetuals), `FUTURES`, `OPTION` and `EVENTS`. Options also need `inst_family`, and event contracts `series_id`. Check `tickSz`, `lotSz` and `minSz` before placing an order: sizes are in base currency for spot, and in contracts for derivatives.

The instruments that your own account can trade are in `client.account.instruments`, which needs an API key.

## Tickers

```python
from typed_okx import OKX

async with OKX.new(public=True) as client:
  ticker = (await client.market.ticker('BTC-USDT'))[0]
  print(ticker['last'], ticker['bidPx'], ticker['askPx'])

  swaps = await client.market.tickers('SWAP')
  print(len(swaps))
```

## Order Book

```python
from typed_okx import OKX

async with OKX.new(public=True) as client:
  book = (await client.market.books('BTC-USDT', sz=5))[0]
  for price, size, _, orders in book['asks']:
    print(price, size, orders)
```

`sz` is the number of levels per side: 1 by default, and at most 400. Each level is the price, the size, a deprecated `0` and the number of orders.

## Candles

```python
from typed_okx import OKX

async with OKX.new(public=True) as client:
  for candle in await client.market.candles('BTC-USDT', bar='1H', limit=24):
    start, open_, high, low, close, *_, confirm = candle
    print(start, open_, high, low, close, confirm)
```

- Candles come newest first. The first one can still be open, with `confirm` at `'0'`.
- `candles` has the latest 1,440, up to 300 per call. `candles_history` goes back years.
- From `6H` up, periods start in UTC+8. For UTC, use the bars that end in `utc`, such as `1Dutc`.
- For a longer range, see [Paginate Through Results](paginate-through-results.md).

## Recent Trades

```python
from typed_okx import OKX

async with OKX.new(public=True) as client:
  for trade in await client.market.trades('BTC-USDT', limit=50):
    print(trade['ts'], trade['side'], trade['px'], trade['sz'])
```

It returns up to 500 trades. `trades_history` covers the last 3 months.

## Perpetuals

```python
from typed_okx import OKX

async with OKX.new(public=True) as client:
  funding = await client.public.funding_rate('BTC-USDT-SWAP')
  past = await client.public.funding_rate_history('BTC-USDT-SWAP', limit=10)
  mark = await client.public.mark_price('SWAP', inst_id='BTC-USDT-SWAP')
  interest = await client.public.open_interest('SWAP', inst_id='BTC-USDT-SWAP')
  print(funding, past, mark, interest)
```

`client.public` also has index prices, price limits, position tiers and option data. `client.statistics` has long/short ratios, taker volume and open interest history.
