# Paginate Through Results

History comes in pages. Each paged call has a `_paged` variant that requests the next page for
you, with the same filters minus `cursor` or `offset`:

| Group | Paged calls |
| --- | --- |
| `client.account` | `trade_history_paged`, `funding_history_paged`, `balance_history_paged`, `payout_history_paged`, `deposit_history_paged`, `withdrawal_history_paged`, `spot_balance_history_paged`, `spot_deposit_history_paged`, `spot_withdrawal_history_paged` |
| `client.orders` | `history_paged`, `history_records_paged` |
| `client.order_strategies` | `open_paged`, `history_paged` |
| `client.twap` | `history_paged`, `records_paged`, `record_history_paged` |
| `client.markets` | `historical_funding_paged` |
| `client.builder` | `trades_paged`, `leaderboard_paged` |

## Every Row At Once

Await the call to get every page as one list:

```python
from datetime import datetime, timezone
from typed_pacifica import Pacifica

async with Pacifica.new() as client:
  trades = await client.account.trade_history_paged(
    symbol='BTC',
    start_time=datetime(2026, 11, 1, tzinfo=timezone.utc),
    end_time=datetime(2026, 11, 30, tzinfo=timezone.utc),
    limit=1000,
  )
  print(len(trades))
```

`limit` is the page size, not the total. Each page is one request against your
[rate limit](../reference/limits.md), so prefer large pages. With both times set, trade history
covers at most 30 days.

## One Page At A Time

Iterate to handle pages as they arrive, and stop when you have enough:

```python
from datetime import datetime, timezone
from typed_pacifica import Pacifica

since = datetime(2026, 12, 1, tzinfo=timezone.utc)

async with Pacifica.new(public=True) as client:
  async for page in client.markets.historical_funding_paged(symbol='BTC', limit=500):
    for rate in page:
      print(rate['created_at'], rate['next_funding_rate'])
    if page[-1]['created_at'] < since:
      break
```

## Resuming

`pages()` also gives the position of the next page, so you can save it and continue later:

```python
from typed_pacifica import Pacifica

async with Pacifica.new() as client:
  walk = client.account.funding_history_paged(limit=1000)
  cursor = None
  async for page in walk.pages():
    print(len(page.rows))
    cursor = page.next
    break
  if cursor is not None:
    rest = await walk.resume(cursor)
```

Candles have no pages. Move `start_time` and `end_time` yourself, at most 4000 candles per call.
