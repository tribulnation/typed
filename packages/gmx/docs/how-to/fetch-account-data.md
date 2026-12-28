# Fetch Account Data

Everything on GMX is public by address: these reads need no wallet, and work for any account.
Replace `0x...` with the address; with a wallet, yours is `client.address`.

## Positions

```python
from typed_gmx import GMX

address = '0x...'

async with GMX.new(public=True) as client:
  for position in await client.api.positions.list(address, include_related_orders=True):
    side = 'long' if position['isLong'] else 'short'
    print(position['indexName'], position['poolName'], side, position['sizeInUsd'] / 10**30)
    print(position['markPrice'] / 10**30, position['pnlAfterAllFees'] / 10**30)
    for order in position.get('relatedOrders', []):
      print('  order', order['key'], order['orderType'])
```

A position is one account, market, collateral token and side. `positions.get` and collateral
changes take its `contractKey`, not its `key`. `liquidationPrice` is absent when no price
liquidates it, and `leverage` is in basis points (`50000` is 5x).

## Open Orders

```python
from typed_gmx import GMX

address = '0x...'

async with GMX.new(public=True) as client:
  tokens = {t['address']: t['decimals'] for t in await client.api.tokens.list()}
  index = {m['marketTokenAddress']: m['indexTokenAddress'] for m in await client.api.markets.list()}
  for order in await client.api.orders.list(address):
    if order['marketAddress'] in index and order['orderType'] in (3, 5, 6, 8):
      decimals = tokens[index[order['marketAddress']]]
      print(order['key'], order['orderType'], order['triggerPrice'] * 10**decimals / 10**30)
    if order['isFrozen'] or order['pendingChange']:
      print('  frozen:', order['isFrozen'], 'pending change:', order['pendingChange'])
```

An order's prices are in the [contract price format](../reference/numbers.md#two-price-formats),
unlike a position's. `orderType` is a number:

| `orderType` | Order |
| - | - |
| `0`, `1` | Market swap, limit swap |
| `2`, `3`, `8` | Market, limit and stop increase |
| `4`, `5`, `6` | Market, take-profit (limit) and stop-loss decrease |
| `7` | Liquidation |

A frozen order failed to execute and waits for an edit or a cancel. `pendingChange` is a change
that was requested and is not in effect: until then the order can still execute as it is. See
[Edit & Cancel Orders](edit-and-cancel-orders.md).

## Trades

```python
from typed_gmx import GMX

address = '0x...'

async with GMX.new(public=True) as client:
  page = await client.api.trades.list(address=address, actions=['OrderExecuted'], limit=50)
  for trade in page['trades']:  # newest first
    print(trade['timestamp'], trade['orderType'], trade.get('sizeDeltaUsd', 0) / 10**30)
```

Without `actions` it has every order event: created, edited, cancelled and frozen too. An unknown
`symbol` filter is ignored, so prefer `market_address`. `api.trades.search` has finer filters and
can read every account; [Paginate Through Results](paginate-through-results.md) walks the pages.

## Balances & Allowances

```python
from typed_gmx import GMX

address = '0x...'

async with GMX.new(public=True) as client:
  for token in await client.api.wallet_balances(address):
    if token['balance']:
      print(token['symbol'], token['balance'] / 10**token['decimals'])
  allowances = await client.api.allowances(address, spender='router')
  print({a['symbol']: a['allowance'] for a in allowances if a['allowance']})
```

Balances are the wallet's own: collateral in positions and funds in a GMX Account are not in
them. `spender` is a name, `router` or `glv`.

## Performance

```python
from typed_gmx import GMX

address = '0x...'

async with GMX.new(public=True) as client:
  summary = await client.indexer.resolvers.account_pnl_summary_stats(account=address)
  days = await client.indexer.resolvers.account_pnl_history_stats(address)
```

For events, fees and claims, see [Query History](query-history.md).
