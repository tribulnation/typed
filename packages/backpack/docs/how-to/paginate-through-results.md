# Paginate Through Results

History comes in pages. Each paged call has a `_paged` variant that asks for the next page for you:

| Group | Paged calls |
| --- | --- |
| `client.order` | `fills_paged`, `history_paged` |
| `client.position` | `funding_payments_paged`, `history_paged` |
| `client.capital` | `deposits_paged`, `withdrawals_paged`, `settlement_history_paged`, `dust_history_paged` |
| `client.borrow_lend` | `history_paged`, `interest_history_paged`, `position_history_paged` |
| `client.rfq` | `history_paged`, `quote_history_paged`, `fill_history_paged`, `quote_fill_history_paged` |
| `client.vaults` | `mint_history_paged`, `redeem_history_paged` |
| `client.futures` | `funding_interval_rates_paged` |

## Every Row At Once

```python
from datetime import datetime, timezone
from typed_backpack import Backpack

async with Backpack.new() as client:
  fills = await client.order.fills_paged(
    from_=datetime(2026, 11, 1, tzinfo=timezone.utc),
    to=datetime(2026, 12, 1, tzinfo=timezone.utc),
    limit=1000,
  )
  print(len(fills))
```

`limit` is the page size, not the total.

## One Page At A Time

```python
from datetime import datetime, timezone
from typed_backpack import Backpack

since = datetime(2026, 12, 1, tzinfo=timezone.utc)

async with Backpack.new(public=True) as client:
  async for page in client.futures.funding_interval_rates_paged(
    'SOL_USDC_PERP', limit=1000
  ):
    for rate in page:
      print(rate['intervalEndTimestamp'], rate['fundingRate'])
    if page[-1]['intervalEndTimestamp'] < since:
      break
```

Pages count rows from the newest. A row that arrives while you read moves the others along, so one
can come twice:

- `order.fills`, `capital.deposits`, `capital.withdrawals`, `capital.settlement_history` and
  `borrow_lend.history` take a `to`: a fixed one in the past avoids it.
- Where a call takes `sort_direction`, `'Asc'` puts new rows at the end.
- For funding rates, drop those whose `intervalEndTimestamp` you have already read.

`client.trades.historical` has no paged variant: it reaches only the newest 10,000 trades, with
`offset` and `limit`.
