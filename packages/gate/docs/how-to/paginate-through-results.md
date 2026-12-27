# Paginate Through Results

Gate returns long lists in pages. Methods that end in `_paged` walk them for you.

## Every Page

```python
from datetime import datetime, timezone

from typed_gate import Gate

async with Gate.new(public=True) as client:
  async for page in client.futures.funding_rate_history_paged(
    'BTC_USDT', settle='usdt', from_=datetime(2026, 11, 1, tzinfo=timezone.utc)
  ):
    print(len(page), page[0]['t'])
```

To get all the rows in one list, await it instead:

```python
from typed_gate import Gate

async with Gate.new() as client:
  fills = await client.futures.my_trades_paged('usdt', contract='BTC_USDT')
  print(len(fills))
```

## Page Size

Pass `limit`, or `page_size` where the method has that name. Gate's default is often 100 or less, and its maximum depends on the method: a larger page means fewer requests.

A walk ends when Gate returns an empty page, so it usually makes one request more than there are pages.

## Lists That Change

Most lists are numbered pages. If a new row appears while you walk them, the rest move, and one row can come twice. If a row leaves the list, one can be skipped: a walk over open orders is not an exact picture, so prefer a `limit` that fits them in one page.

For a history, pass `to`, so that new rows stay out:

```python
from datetime import datetime, timedelta, timezone

from typed_gate import Gate

async with Gate.new() as client:
  now = datetime.now(timezone.utc)
  fills = await client.spot.my_trades_paged(from_=now - timedelta(days=30), to=now)
  print(len(fills))
```

Pass both ends. With only one, or none, Gate returns 7 days of spot fills. A range can be 30 days at most, so walk an older history one range at a time.

Funding rates go back 180 days if you pass `from_`, and to the first one if you do not.

## Candles

Candles have no `_paged` method. Ask for one range of time after another, as in [Fetch Market Data](fetch-market-data.md#candles).

## Resume After An Error

`pages()` gives each page with the state of the next one, so a long walk can continue where it stopped:

```python
from typed_gate import Gate, NetworkError

async with Gate.new() as client:
  walk = client.futures.my_trades_paged('usdt')
  try:
    async for page in walk.pages():
      print(len(page.rows))
      if page.next is not None:
        walk = walk.resume(page.next)
  except NetworkError:
    rest = await walk
    print(len(rest))
```

The client does not slow down on its own. If Gate says that you are sending too many requests, it raises `RateLimited`.

## Not Tested Live

Some walks of public lists ran against Gate. Those of private lists have never run on a real or test account: they follow Gate's documentation.
