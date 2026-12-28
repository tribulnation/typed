# Paginate Through Results

`orders.history` and `fills.list` return up to 500 rows per page, newest first. Their `_paged` versions ask for the next pages for you.

## One Page At A Time

```python
from datetime import datetime, timedelta, timezone
from typed_variational import Variational

async with Variational.new(environment='testnet') as client:
  week_ago = datetime.now(timezone.utc) - timedelta(days=7)
  async for fills in client.fills.list_paged(start=week_ago, limit=500):
    for fill in fills:
      print(fill['created_at'], fill['symbol'], fill['size'])
```

## Everything At Once

```python
from datetime import datetime, timedelta, timezone
from typed_variational import Variational

async with Variational.new(environment='testnet') as client:
  day_ago = datetime.now(timezone.utc) - timedelta(days=1)
  orders = await client.orders.history_paged(symbol='BTC-PERP', start=day_ago, limit=500)
```

Every page is a request, and Variational limits them: use a large `limit`, and a `start` when you can.

## One Market

With `symbol`, `start` is required, and it can be at most 7 days before `end`, or before now without an `end`. For longer, ask for one week after another, or leave `symbol` out.

## By Hand

```python
from typed_variational import Variational

async with Variational.new(environment='testnet') as client:
  page = await client.fills.list(limit=100)
  cursor = page.get('next')
  if cursor:
    older = await client.fills.list(limit=100, cursor=cursor)
```

Keep the same filters from page to page. `next` leads to older rows and `prev` to newer ones.
