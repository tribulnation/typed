# Paginate Through Results

History comes in pages: `dataList` holds the rows, and `nextPageOffsetData` the token of the next
page, empty on the last one. Each paged call has a `_paged` variant that follows the token for
you:

- `client.order`: `active_paged`, `history_paged`, `fills_paged`
- `client.account`: `collateral_transactions_paged`, `position_transactions_paged`,
  `position_terms_paged`, `position_orders_paged`, `asset_snapshots_paged`, `list_paged`
- `client.quote`: `kline_paged`
- `client.funding`: `history_paged`

`position_orders` is the exception: its rows are in `orderList`, and it takes a `page` number and a
`page_size` instead of a token and a `size`.

They all take the same filters as the single-page call. `size` is the number of rows per page, not
the total.

## Every Row At Once

Await a paged call to get every page as one list. Set a start time, or it reads the whole
history:

```python
from datetime import datetime, timedelta, timezone
from typed_edgex import EdgeX

async with EdgeX.new() as client:
  fills = await client.order.fills_paged(
    filter_contract_id_list=['30000001'],
    filter_start_created_time_inclusive=datetime.now(timezone.utc) - timedelta(days=7),
    size=100,
  )
  print(len(fills))
```

## One Page At A Time

Iterate to handle pages as they arrive, and stop whenever you have enough:

```python
from typed_edgex import EdgeX

async with EdgeX.new() as client:
  async for page in client.account.collateral_transactions_paged(size=100):
    for change in page:
      print(change['createdTime'], change['type'], change['deltaAmount'])
```

## Candles And Funding

These are public, and come newest first:

```python
from datetime import datetime, timedelta, timezone
from typed_edgex import EdgeX

async with EdgeX.new(public=True) as client:
  end = datetime.now(timezone.utc)
  candles = await client.quote.kline_paged(
    contract_id='30000001',
    kline_type='MINUTE_1',
    price_type='LAST_PRICE',
    filter_begin_kline_time_inclusive=end - timedelta(days=2),
    filter_end_kline_time_exclusive=end,
    size=1000,
  )
  settlements = await client.funding.history_paged(
    contract_id='30000001',
    filter_settlement_funding_rate=True,
    filter_begin_time_inclusive=end - timedelta(days=30),
    filter_end_time_exclusive=end,
    size=100,
  )
  print(len(candles), len(settlements))
```

## Resuming A Walk

`pages()` gives each page with the token of the next one. Save it to continue later:

```python
from typed_edgex import EdgeX

async with EdgeX.new() as client:
  walk = client.order.history_paged(size=100)
  token = None
  async for page in walk.pages():
    print(len(page.rows))
    token = page.next
    break
  if token is not None:
    rest = await walk.resume(token)
```

A page that fails is not retried. Reading it again is safe: resume from the last token you got.
