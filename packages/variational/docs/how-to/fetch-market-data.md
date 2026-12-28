# Fetch Market Data

Variational has two APIs. The trading API has instruments and prices, and needs an API key. The older one has funding rates, open interest, volume and quotes, and is public.

Neither has an order book, candles, public trades or streams: on Variational you trade against a quote, not against other orders.

## Funding, Open Interest & Quotes

```python
from typed_variational import Variational

async with Variational.new(public=True) as client:
  stats = await client.legacy.stats()
  for market in stats['listings']:
    if market['contract_type'] == 'perpetual' and market['funding'] is not None:
      print(market['ticker'], market['funding']['last']['interval_rate'])
```

One call returns every market. `contract_type` tells perpetuals from swaps, whose funding has separate rates for longs and shorts.

Rates are fractions: `0.0001` is 0.01%. `interval_rate` is per payment, and `interval_seconds` says how often payments come.

`quotes` has a bid and an ask for whole orders of several sizes:

```python
from typed_variational import Variational

async with Variational.new(public=True) as client:
  stats = await client.legacy.stats()
  btc = next(market for market in stats['listings'] if market['ticker'] == 'BTC-PERP')
  quotes = btc.get('quotes')
  if quotes is not None and 'size_100k' in quotes:
    print(quotes['updated_at'], quotes['size_100k']['bid'], quotes['size_100k']['ask'])
```

They are indicative: an order may fill at another price. Variational may serve quotes up to 10 minutes old, so check `updated_at`. A market without quotes has no `quotes`, and only the largest markets have `size_1m`.

Variational allows 10 of these requests every 10 seconds per IP address.

## Instruments

```python
from typed_variational import Variational

async with Variational.new(environment='testnet') as client:
  instruments = (await client.instruments.list())['results']
  btc = await client.instruments.get('BTC-PERP')
  print(btc.get('size_step'), btc['min_notional'], btc['price_precision'])
```

Orders must respect these three. `size_step` can change with the price, so read it again from time to time.

## Prices

```python
from typed_variational import Variational

async with Variational.new(environment='testnet') as client:
  tickers = (await client.ticker.list())['results']
  btc = await client.ticker.get('BTC-PERP')
  print(btc.get('mark_price'), btc.get('index_price'), btc.get('updated_at'))
```

If a market stops being quoted, its last prices stay: check `updated_at`.

## API Status

```python
from typed_variational import Variational

async with Variational.new(environment='testnet') as client:
  print((await client.info.status())['status'])
```
