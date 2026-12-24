# Fetch Market Data

`client.meta`, `client.quote` and `client.funding` are public: build the client with
`public=True` and no keys.

## Look Up A Contract

Contracts are named by id, not by symbol: `30000001` is `BTCUSDC`. Get the ids, and the trading
rules, from the metadata:

```python
from typed_edgex import EdgeX

async with EdgeX.new(public=True) as client:
  metadata = await client.meta.metadata()
  contracts = {
    contract['contractName']: contract for contract in metadata['contractList']
  }
  btc = contracts['BTCUSDC']
  print(btc['contractId'])  # 30000001
  print(btc['tickSize'], btc['stepSize'], btc['minOrderSize'])
```

The answer is large and changes rarely, so fetch it once and keep it. Coins have ids too, in
`metadata['coinList']`: `1000` is USDC.

An unknown id in the ticker is not an error: edgeX answers with an empty list.

## Prices

```python
from typed_edgex import EdgeX

async with EdgeX.new(public=True) as client:
  [btc] = await client.quote.ticker('30000001')
  print(btc['lastPrice'], btc['markPrice'], btc['oraclePrice'])
  print(btc['fundingRate'], btc['nextFundingTime'])
  tickers = await client.quote.ticker()  # every contract
```

The ticker's `fundingRate` is the forecast for the next settlement, at `nextFundingTime`. For
the rate already settled, see [Funding](#funding).

## Order Book

```python
from typed_edgex import EdgeX

async with EdgeX.new(public=True) as client:
  [book] = await client.quote.depth('30000001', level=15)
  if book['bids'] and book['asks']:
    bid, ask = book['bids'][0], book['asks'][0]
    print(bid['price'], bid['size'], ask['price'], ask['size'])
```

`level` is the number of prices per side, `15` or `200`.

## Candles

```python
from datetime import datetime, timedelta, timezone
from typed_edgex import EdgeX

async with EdgeX.new(public=True) as client:
  end = datetime.now(timezone.utc)
  page = await client.quote.kline(
    contract_id='30000001',
    kline_type='HOUR_1',
    price_type='LAST_PRICE',
    filter_begin_kline_time_inclusive=end - timedelta(days=1),
    filter_end_kline_time_exclusive=end,
    size=24,
  )
  for candle in page['dataList']:
    print(candle['klineTime'], candle['open'], candle['close'], candle['size'])
```

Candles come newest first, up to 1000 per page, and the first one may still be open. Only
`LAST_PRICE` candles have volume. For a longer range, see
[Paginate Through Results](paginate-through-results.md#candles-and-funding).

## Funding

```python
from typed_edgex import EdgeX

async with EdgeX.new(public=True) as client:
  [current] = await client.funding.latest(['30000001'])
  print(current['fundingRate'], current['fundingTime'])  # last settlement
  print(current['forecastFundingRate'])  # next settlement
  page = await client.funding.history(
    contract_id='30000001', filter_settlement_funding_rate=True, size=10
  )
  for rate in page['dataList']:
    print(rate['fundingTime'], rate['fundingRate'])
```

Without `filter_settlement_funding_rate=True` the history has a row per minute.
`predictedFundingRate` is not a forecast, despite its name: it is the interest rate per
settlement interval.
