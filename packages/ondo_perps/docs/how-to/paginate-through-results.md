# Paginate Through Results

History comes in pages. Each paged call has a `_paged` variant that requests the next page for you,
with the same filters minus `cursor`:

| Group | Paged calls |
| --- | --- |
| `client.orders` | `list_paged` |
| `client.fills` | `list_paged` |
| `client.twap_orders` | `history_paged` |
| `client.market_data` | `trades_paged` |
| `client.funding_rate` | `history_paged`, `payments_paged` |
| `client.margin_account` | `liquidation_history_paged` |
| `client.spot.trading` | `orders_paged`, `fills_paged` |
| `client.spot.balances` | `transfers_paged` |
| `client.spot.market_data` | `trades_paged` |

## Every Row At Once

Await the call to get every page as one list:

```python
from datetime import datetime, timezone
from typed_ondo_perps import OndoPerps

async with OndoPerps.new() as client:
  fills = await client.fills.list_paged(
    market='XAU-USD.P',
    start_time=datetime(2026, 12, 1, tzinfo=timezone.utc),
    end_time=datetime(2026, 12, 24, tzinfo=timezone.utc),
  )
  print(len(fills))
```

`limit` is the page size, not the total: up to 1000, which is also the default. Each page is one
request against your [rate limit](../reference/limits.md).

## One Page At A Time

Iterate to handle pages as they arrive, and stop when you have enough:

```python
from datetime import datetime, timedelta, timezone
from typed_ondo_perps import OndoPerps

since = datetime.now(timezone.utc) - timedelta(hours=1)

async with OndoPerps.new(public=True) as client:
  async for page in client.market_data.trades_paged(market='XAU-USD.P', limit=500):
    for trade in page:
      print(trade['time'], trade['price'], trade['size'])
    if not page or page[-1]['time'] < since:
      break
```

## Resuming

`pages()` also gives the position of the next page, so you can save it and continue later:

```python
from typed_ondo_perps import OndoPerps

async with OndoPerps.new() as client:
  walk = client.funding_rate.payments_paged()
  cursor = None
  async for page in walk.pages():
    print(len(page.rows))
    cursor = page.next
    break
  if cursor is not None:
    rest = await walk.resume(cursor)
```
