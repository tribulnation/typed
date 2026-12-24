# Paginate Through Results

OKX returns long lists in pages, newest first. Methods that end in `_paged` walk them for you.

## Every Page

```python
from datetime import datetime, timedelta, timezone

from typed_okx import OKX

async with OKX.new(public=True) as client:
  start = datetime(2026, 1, 1, tzinfo=timezone.utc)
  end = datetime(2026, 2, 1, tzinfo=timezone.utc)
  async for page in client.market.candles_history_paged(
    'BTC-USDT', bar='1H', before=start - timedelta(milliseconds=1), after=end
  ):
    print(len(page), page[0][0])
```

OKX leaves out the row at `before`: one millisecond less keeps the one at `start`.

To get all the rows in one list, await it instead:

```python
from typed_okx import OKX

async with OKX.new() as client:
  fills = await client.trade.fills_history_paged('SPOT')
  print(len(fills))
```

## Which Way Is `after`?

OKX's names refer to the list, not to time:

- `after` returns what comes **after** in the list: **older** rows
- `before` returns **newer** rows

On most methods, neither includes the row or time that you pass. What they take depends on the method:

| Rows | `after` and `before` | To choose a time range |
|---|---|---|
| Candles, funding rates and other market history | `datetime` | `before=start - timedelta(milliseconds=1), after=end` |
| Public trades | `tradeId` | |
| Fills and account bills | `billId` | `begin=start, end=end` |
| Order history | `ordId` | `begin=start, end=end` |
| Open orders | `ordId` | |
| Earn orders, loans, bots and copy trading | the identifier of the row, such as `algoId` | |
| `statistics` | | `begin=start, end=end`. The `contract_...` methods leave out the row at `begin` too, so pass `start - timedelta(milliseconds=1)` |

```python
from datetime import datetime, timedelta, timezone

from typed_okx import OKX

async with OKX.new() as client:
  yesterday = datetime.now(timezone.utc) - timedelta(days=1)
  bills = await client.account.bills_paged(begin=yesterday)
  print(len(bills))
```

Spread and block trading call them `end_id` (older) and `begin_id` (newer), and so does `finance.dual_investment`. `finance.okusd` only takes `begin` and `end`.

Most `_paged` methods that go by identifier do not take `before` or `begin_id`. OKX answers it with the rows next to that identifier, not the newest ones, so a walk towards older rows would miss the newest. Use `begin`, or `before` in the plain method.

## One Page At A Time

The plain methods return one page. Pass the identifier of its last row as `after` to get the next one:

```python
from typed_okx import OKX

async with OKX.new() as client:
  page = await client.trade.fills_history('SPOT', limit=100)
  while page:
    print(len(page))
    page = await client.trade.fills_history('SPOT', limit=100, after=page[-1]['billId'])
```

Some lists have no `_paged` method:

- **Announcements**, `copy_trading.public_lead_traders`, `affiliate.tvb.invitee_list` and the sub-accounts of `broker.dma` take a page number, `page`.
- **Position history** takes the last row's `uTime` as `after`. OKX returns all the positions of one `uTime` together, so none is lost.
- **Funding bills:** with `paging_type='2'`, `funding.bills_history` takes the last row's `billId`.
- **Block trades:** `block.trades` and `block.public_structure_trades` take the last row's `blockTdId` as `end_id`. It is empty for a trade of several accounts.
- **Lending rates:** with `ccy`, the rate histories of `finance.simple_earn` take the last row's `ts` as `after`.
- **Deposits, withdrawals and `funding.bills`** only take a time, and leave out the rows of that exact time. Two rows can share it, so passing the last row's time can lose one. Ask from 1 ms later, and drop the rows that you already have:

```python
from datetime import timedelta

from typed_okx import OKX

async with OKX.new() as client:
  page = await client.funding.deposit_history(limit=100)
  deposits = {deposit['depId']: deposit for deposit in page}
  while len(page) == 100:
    after = page[-1]['ts'] + timedelta(milliseconds=1)
    page = await client.funding.deposit_history(after=after, limit=100)
    deposits |= {deposit['depId']: deposit for deposit in page}
  print(len(deposits))
```

The savings and staking histories of `finance`, and `positions_history` and `event_history` of signal bots, also take a time that two rows can share.

## Resume After An Error

`pages()` gives each page with the state of the next one, so a long walk can continue where it stopped:

```python
from typed_okx import OKX, NetworkError

async with OKX.new() as client:
  walk = client.trade.fills_history_paged('SPOT')
  try:
    async for page in walk.pages():
      print(len(page.rows))
      if page.next is not None:
        walk = walk.resume(page.next)
  except NetworkError:
    rest = await walk
    print(len(rest))
```

The client does not slow down on its own. If OKX says that you are sending too many requests, it raises `RateLimited`.

## Not Tested Live

`account.spot_borrow_repay_history_paged` and `trade.one_click_repay_history_v2_paged` were never run over real rows, which need an account with loans. Nor were those of earn products, loans, bots, RFQs, quotes, affiliates and GLP-C, and those of your own spread orders and copy trading. They follow OKX's documentation.
