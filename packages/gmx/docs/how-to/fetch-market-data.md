# Fetch Market Data

All market data is public: build the client with `public=True`.

A market is identified by its market token address (`marketTokenAddress`). Its symbol, such as
`ETH/USD [WETH-USDC]`, names the index token and the two tokens of the pool: several markets can
follow the same price with different pools.

## Markets

```python
from typed_gmx import GMX

async with GMX.new(public=True) as client:
  markets = await client.api.markets.list()
  eth = next(m for m in markets if m['symbol'] == 'ETH/USD [WETH-USDC]')
  print(eth['marketTokenAddress'], eth['indexTokenAddress'], eth['minPositionSizeUsd'] / 10**30)
```

`api.markets.info()` adds fees, limits, liquidity and rates; `config()` and `values()` are the
settled and the changing half of it. `api.tokens.list()` has every token's address and decimals.

## Prices

```python
from typed_gmx import GMX

async with GMX.new(public=True) as client:
  [ticker] = await client.api.markets.tickers(symbols=['ETH/USD [WETH-USDC]'])
  print(ticker['markPrice'] / 10**30, ticker['priceChangePercent24hBps'] / 100)
  print(ticker['longInterestUsd'] / 10**30, ticker['availableLiquidityLong'] / 10**30)
```

An unknown symbol is left out of the answer, not refused. Amounts are integers with 30 decimals:
see [Numbers & Units](../reference/numbers.md), also for `client.oracle.tickers()`, whose prices
have another format.

## Room for a Position

```python
from typed_gmx import GMX

async with GMX.new(public=True) as client:
  room = await client.api.markets.trading_capacity('ETH/USD [WETH-USDC]', direction='long')
  print(room['availableLiquidity'] / 10**30, room['limitingFactor'])
```

## Book

```python
from typed_gmx import GMX

market = '0x70d95587d40A2caf56bd97485aB3Eec10Bee6336'  # ETH/USD [WETH-USDC]

async with GMX.new(public=True) as client:
  book = await client.api.markets.book(market, depth=5)
  for price, size in book['asks']:  # Decimal, in USD and in index tokens
    print(price, size)
```

GMX has no resting orders. The levels show the price impact that opening or increasing a position
of each size would have, without fees; reducing one can fill at another price. Arbitrum only.

## Candles

```python
from datetime import datetime, timedelta, timezone
from typed_gmx import GMX

market = '0x70d95587d40A2caf56bd97485aB3Eec10Bee6336'

async with GMX.new(public=True) as client:
  since = datetime.now(timezone.utc) - timedelta(days=1)
  prices = await client.api.prices.ohlcv('ETH', timeframe='1h', since=since)  # newest first
  volumes = await client.api.markets.candles(market, period='1h', limit=24)  # oldest first
  print(prices[0]['close'], volumes[-1]['volume'], volumes[-1]['trades'])
```

`prices.ohlcv` has oracle prices, from `1m` to `1d`, without volume. `markets.candles` adds the
market's volume, only for `1h` and `1d` and only on Arbitrum.

## Funding & Borrowing Rates

```python
from typed_gmx import GMX

market = '0x70d95587d40A2caf56bd97485aB3Eec10Bee6336'

async with GMX.new(public=True) as client:
  [ticker] = await client.api.markets.tickers(addresses=[market])
  print(ticker['fundingRateLong'] / 10**30, ticker['netRateLong'] / 10**30)  # per hour

  [history] = await client.api.rates('7d', address=market)
  for rates in history['ratesSnapshots'][:3]:  # hourly, newest first
    print(rates['timestamp'], rates['fundingRateLong'] * 3600 / 10**30)  # per second, made hourly
```

A negative funding or net rate is what that side pays. The period, the sign and even the unit
change between calls: see [Rates](../reference/numbers.md#rates).

## Signed Oracle Prices

```python
from typed_gmx import GMX

async with GMX.new(public=True) as client:
  signed = await client.oracle.signed_prices()
  tickers = await client.oracle.tickers()
  print(len(signed['signedPrices']), tickers[0]['tokenSymbol'], tickers[0]['updatedAt'])
```

These are the prices that orders execute at.

## Protocol Statistics

```python
from typed_gmx import GMX

async with GMX.new(public=True) as client:
  summary = await client.api.stats.summary()  # volume, fees, open interest and more
  volume = await client.api.stats.timeseries('volume.total', group_by='network')
```

See GMX's [API overview](https://docs.gmx.io/docs/api/overview/).
