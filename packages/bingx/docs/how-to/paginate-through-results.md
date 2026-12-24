# Paginate Through Results

BingX returns long lists in pages. Many methods have a `_paged` variant that reads them all:
candles, funding rates, fills, past positions, spot orders, transfers, deposits, withdrawals and
announcements, among others.

## One Page At A Time

The plain method makes one request:

```python
from datetime import datetime, timedelta, timezone

from typed_bingx import BingX

async with BingX.new(public=True) as client:
  end = datetime.now(timezone.utc)
  candles = await client.swap.market.klines(
    'BTC-USDT', interval='1h', start_time=end - timedelta(days=7), end_time=end, limit=100
  )
  print(len(candles))
```

## Every Page

The `_paged` method takes the same arguments, without the page number or offset. Await it to get every row:

```python
from datetime import datetime, timedelta, timezone

from typed_bingx import BingX

async with BingX.new(public=True) as client:
  end = datetime.now(timezone.utc)
  candles = await client.swap.market.klines_paged(
    'BTC-USDT', interval='1h', start_time=end - timedelta(days=60), end_time=end
  )
  print(len(candles))
```

Or iterate over it to get one page at a time:

```python
from datetime import datetime, timedelta, timezone

from typed_bingx import BingX

async with BingX.new(public=True) as client:
  end = datetime.now(timezone.utc)
  async for page in client.swap.market.funding_rate_paged(
    'BTC-USDT', start_time=end - timedelta(days=60), end_time=end
  ):
    print(len(page), page[0]['fundingTime'])
```

- Candles and funding rates go from the newest to the oldest. Pass `start_time`, or they go on as
  far back as BingX has data. On spot, asking for candles that are too old is an error.
- `client.spot.market.historical_klines_paged` is the exception: it goes from the oldest to the newest
  and needs `start_time`.
- `client.spot.market.historical_trades_paged` has no start: iterate over it and stop when you have
  enough, instead of awaiting it.

## Account History

```python
from datetime import datetime, timedelta, timezone

from typed_bingx import BingX

async with BingX.new() as client:
  now = datetime.now(timezone.utc)
  fills = await client.swap.trade.fills_paged(
    'BTC-USDT', start_ts=now - timedelta(days=7), end_ts=now
  )
  deposits = await client.wallet.deposit_history_paged(coin='USDT')
  print(len(fills), len(deposits))
```

`client.swap.account.income`, `client.swap.trade.order_history`, `client.swap.trade.all_orders` and
`client.spot.trade.fills` have no paged variant. Ask for short time ranges instead.
