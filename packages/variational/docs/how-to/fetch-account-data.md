# Fetch Account Data

These calls need an [API key](../api-keys.md). Amounts are in USDC, at current mark prices.

## Equity & Margin

```python
from typed_variational import Variational

async with Variational.new(environment='testnet') as client:
  account = await client.account.summary()
  print(account['equity'], account['unrealized_pnl'])
  print(account['cross']['available'])
```

`cross.available` is what new positions can use. `isolated` has one entry per market with its own collateral.

## Positions

```python
from typed_variational import Variational

async with Variational.new(environment='testnet') as client:
  for position in (await client.account.positions())['results']:
    print(position['symbol'], position['size'], position['unrealized_pnl'])
  btc = await client.account.position('BTC-PERP')
```

`size` is negative for a short position. `position` answers for a market you have no position in too, with a `size` of zero.

## Trades

```python
from datetime import datetime, timedelta, timezone
from typed_variational import Variational

async with Variational.new(environment='testnet') as client:
  day_ago = datetime.now(timezone.utc) - timedelta(days=1)
  page = await client.fills.list(symbol='BTC-PERP', start=day_ago, limit=50)
  for fill in page['results']:
    print(fill['created_at'], fill['side'], fill['size'], fill['price'])
```

With `symbol`, `start` is required and one call covers at most 7 days. Newest first, liquidations and settlements included: see `type`. For more than one page, see [Paginate Through Results](paginate-through-results.md).

A trade can show up a few seconds late, behind newer ones. To follow your trades, ask again from 10 seconds before your last request, and skip those you already know by `trade_id`.

There are no calls for deposits, transfers or funding payments. A position's `cum_funding` has its funding since it was opened.
