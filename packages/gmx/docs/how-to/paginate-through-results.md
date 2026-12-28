# Paginate Through Results

These methods have a `_paged` variant that fetches page after page:

| Method | Pages by |
| - | - |
| `client.api.trades.list_paged` | cursor |
| `client.api.trades.search_paged` | cursor |
| `client.api.markets.candles_paged` | time, backwards |
| `client.api.paxos_transit.orders_paged` | page token |
| `client.oracle.candles_paged` | time, backwards |

The indexer's tables have none: [page them by hand](#the-indexer-by-hand).

## Automatic Pagination

A `_paged` method returns a `PaginatedResponse`: await it for every row, or iterate it for one page
of rows at a time.

```python
from datetime import datetime, timedelta, timezone
from typed_gmx import GMX

address = '0x...'

async with GMX.new(public=True) as client:
  now = datetime.now(timezone.utc)
  month = client.api.trades.list_paged(
    address=address, since=now - timedelta(days=30), until=now, limit=300
  )
  async for trades in month:  # one page at a time
    print(len(trades))

  every = await client.api.trades.list_paged(address=address, until=now, limit=300)  # all at once
```

Set `until` (`to_timestamp` in `search_paged`): otherwise new events shift the pages while you
walk them. A page has 100 events unless you ask for more, up to 300.

Candles go back to the first one unless you stop:

```python
from typed_gmx import GMX

async with GMX.new(public=True) as client:
  total = 0
  async for candles in client.oracle.candles_paged('ETH', period='1h', limit=1000):
    total += len(candles)
    if total >= 3000:
      break
```

## Resume

```python
from datetime import datetime, timezone
from typed_gmx import GMX

address = '0x...'

async with GMX.new(public=True) as client:
  history = client.api.trades.list_paged(address=address, until=datetime.now(timezone.utc))
  async for page in history.pages():
    print(len(page.rows), page.next)  # save page.next to resume later
    if page.next is not None:
      rest = await history.resume(page.next)  # every row after this page
      break
```

`page.next` is `None` after the last page. Retrying a page that failed is safe: it only reads.

## The Indexer by Hand

A query returns 1,000 rows at most. Do not page with `offset`: new rows shift the old ones. Sort by
a time and then by `id`, and ask for what comes after the last row you have:

```python
from typed_gmx import GMX

address = '0x...'

async with GMX.new(public=True) as client:
  account = {'account': {'_eq': address}}
  where = account
  while True:
    rows = await client.indexer.position_change(
      where, order_by=[{'timestamp': 'desc'}, {'id': 'desc'}], limit=1000
    )
    for row in rows:
      print(row['timestamp'], row['type'], row['sizeDeltaUsd'] / 10**30)
    if len(rows) < 1000:
      break
    time, last_id = int(rows[-1]['timestamp'].timestamp()), rows[-1]['id']
    earlier = {'timestamp': {'_lt': time}}
    same_time = {'timestamp': {'_eq': time}, 'id': {'_lt': last_id}}
    where = {'_and': [account, {'_or': [earlier, same_time]}]}
```

The `id` matters because several rows can share a block, and so a time.

## Ranges in Contract Reads

`contracts.reader` lists take `start` and `end`, counted from 0, with `end` left out:

```python
from typed_gmx import GMX

async with GMX.new(public=True, rpc_url='https://arb1.arbitrum.io/rpc') as client:
  first = await client.contracts.reader.get_markets(start=0, end=50)
  second = await client.contracts.reader.get_markets(start=50, end=100)
```

An answer shorter than asked for is the last one. A `start` past the end raises `ApiError`.
