# Paginate Through Results

A method that returns pages has a twin whose name ends in `_paged`, which walks them.

| Where | Methods |
| - | - |
| `client.exchange` | `fills`, `candles_v2`, `stats_history`, `sampled_stats_history` |
| `client.trader` | `trades_v2`, `trade_history`, `account_trades_v2`, `orders_v2`, `account_orders_v2`, `order_history`, `funding_history`, `hourly_funding`, `liquidation_history`, and the collateral histories |
| `client.trader.positions` | `list`, `trades`, `events` |
| `client.notifications` | `list` |

## Walk the Pages

Iterate for one page of rows at a time:

```python
from typed_phoenix import Phoenix

wallet = '...'

async with Phoenix.new(public=True) as client:
  pages = 0
  async for fills in client.trader.trades_v2_paged(
    user_pubkey=wallet, trader_pda_index=0, limit=100
  ):
    for fill in fills:
      print(fill['timestamp'], fill['marketSymbol'], fill['price'])
    pages += 1
    if pages == 3:
      break
```

Or await it for every row at once, when the range is bounded:

```python
from datetime import datetime, timedelta, timezone
from typed_phoenix import Phoenix

async with Phoenix.new(public=True) as client:
  now = datetime.now(timezone.utc)
  candles = await client.exchange.candles_v2_paged(
    symbol='SOL', timeframe='1m', from_=now - timedelta(days=3), to=now
  )
  print(len(candles))
```

Do not await the history of a busy market or trader without a bound: it reads all of it.

## Walk a Long History

After some twenty pages in a row, Phoenix may answer `RateLimited`, which ends the loops above. To
go on, ask for one page at a time and keep the `state` that leads to the next:

```python
import asyncio
from typed_phoenix import Phoenix, RateLimited

wallet = '...'

async with Phoenix.new(public=True) as client:
  walk = client.trader.trades_v2_paged(user_pubkey=wallet, trader_pda_index=0, limit=100)
  state = walk.init
  while state is not None:
    try:
      fills, state = await walk.next(state)
    except RateLimited as error:
      await asyncio.sleep(error.args[-1] or 2)  # then the same page again
      continue
    for fill in fills:
      print(fill['timestamp'], fill['marketSymbol'], fill['price'])
```

Save `state` to go on later, in place of `walk.init`. Every page is a read, so asking for one again
after any error is safe.

## By Hand

```python
from typed_phoenix import Phoenix

async with Phoenix.new(public=True) as client:
  page = await client.exchange.fills(symbol='SOL', limit=100)
  cursor = page.get('nextCursor')
  if cursor:
    older = await client.exchange.fills(symbol='SOL', limit=100, cursor=cursor)
```

`nextCursor` leads to older rows, except in `positions.trades` and `positions.events`, which are
oldest first. The collateral histories call the parameter `next_cursor`.
