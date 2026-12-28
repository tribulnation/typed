# Query History

`client.indexer` reads GMX's history indexer: tables of on-chain events, calculated queries
(`client.indexer.resolvers`) and raw GraphQL. It is public, and needs no node.

## Read a Table

```python
from datetime import datetime, timedelta, timezone
from typed_gmx import GMX

address = '0x...'  # checksummed

async with GMX.new(public=True) as client:
  since = datetime.now(timezone.utc) - timedelta(days=30)
  rows = await client.indexer.trade_action(
    {
      'account': {'_eq': address},
      'eventName': {'_eq': 'OrderExecuted'},
      'timestamp': {'_gte': int(since.timestamp())},
    },
    order_by=[{'timestamp': 'desc'}, {'id': 'desc'}],
    limit=100,
  )
  for row in rows:
    print(row['timestamp'], row['marketAddress'], row['executionPrice'], row['pnlUsd'])
```

`where` takes conditions by column: `_eq`, `_in`, `_gte`, `_lt` and the like, joined with `_and`,
`_or` and `_not`. Inside it, times are epoch seconds. A query returns 1,000 rows at most, which is
also the default: [page through more](paginate-through-results.md#the-indexer-by-hand).

Useful tables:

| Table | Rows |
| - | - |
| `trade_action` | Order events: created, executed, cancelled, updated or frozen |
| `position_change` | Every executed increase and decrease |
| `position`, `order` | Positions and orders, past ones included |
| `position_fees_entity` | Fees of every executed position order, split by kind |
| `claim_action` | Claims of funding and price impact rebates |
| `distribution` | Payouts to accounts, such as referral rewards |
| `funding_rate_snapshot` | Past funding rates |
| `account_stat` | Results of an account by period |

Prices are mostly in the [contract price format](../reference/numbers.md#two-price-formats); each
field's docstring gives its unit.

## Addresses in Filters

Filters compare text, so the capitals of an address matter. Most tables have checksummed
addresses. These columns have them in lowercase, and a checksummed address finds nothing there:

| Table | Column |
| - | - |
| `affiliate` | `id` |
| `affiliate_stat` | `affiliate` |
| `referral_stat` | `referral` |
| `glv_token_balance` | `account` |
| `glv_token_balance_change` | `account` |

```python
from typed_gmx import GMX

address = '0x...'

async with GMX.new(public=True) as client:
  balances = await client.indexer.glv_token_balance({'account': {'_eq': address.lower()}})
```

In `distribution.receiver`, `referral_code_owner.owner` and `trader_referral.id`, some older rows
are in lowercase too. Ask for both: `{'receiver': {'_in': [address, address.lower()]}}`.

## Calculated Queries

```python
from datetime import datetime, timedelta, timezone
from typed_gmx import GMX

address = '0x...'

async with GMX.new(public=True) as client:
  results = await client.indexer.resolvers.account_pnl_summary_stats(account=address)
  print({r['bucketLabel']: r['pnlUsd'] / 10**30 for r in results})

  day_ago = datetime.now(timezone.utc) - timedelta(days=1)
  volumes = await client.indexer.resolvers.positions_volume({'timestamp': day_ago})
```

`resolvers.trade_actions` filters in another dialect: `{'account_eq': address, 'timestamp_gte': ...}`.
Give it a `limit` or a narrow filter, or it may time out.

## Raw GraphQL

For tables without a method, send the query yourself:

```python
from typed_gmx import GMX

async with GMX.new(public=True) as client:
  data = await client.indexer.query(
    'query ($chain: Int!) { Order(where: {chainId: {_eq: $chain}}, limit: 5) { id status } }',
    variables={'chain': client.deployment.chain_id},
  )
  print(data['Order'])
```

The indexer holds every chain in the same tables. Tables and calculated queries are limited to the
client's chain; `query` is not, so filter by `chainId`. Its rows come back as plain `dict`s.

## Is the Indexer Up to Date?

```python
from typed_gmx import GMX

async with GMX.new(public=True) as client:
  status = await client.indexer.resolvers.squid_status()
  print(status['height'])  # last block indexed
```

See GMX's [GraphQL guide](https://docs.gmx.io/docs/api/graphql/).
