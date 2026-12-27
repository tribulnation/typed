# Paginate Through Results

Methods that end in `_paged` read a long history for you, page by page.

Of the methods below, only those for candles and funding rates have been run live. On a real account,
`user_transactions` and `market_user_transactions` have been run without `_paged`, and the other
signed calls on this page not at all.

## Every Row At Once

```python
from datetime import datetime, timedelta, timezone
from typed_bitstamp import Bitstamp

async with Bitstamp.new(public=True) as client:
  candles = await client.market.ohlc_paged(
    'btcusd',
    step=3600,
    limit=1000,
    start=datetime.now(timezone.utc) - timedelta(days=90),
  )
  candles = sorted(candles, key=lambda candle: candle['timestamp'])
  print(len(candles), candles[0]['timestamp'], candles[-1]['timestamp'])
```

Always give `start` for candles. Without it, the walk goes back through the whole history of
the market.

## One Page At A Time

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  pages = client.account.transactions.user_transactions_paged(limit=1000, sort='asc')
  async for page in pages:
    for transaction in page:
      print(transaction['id'], transaction['datetime'], transaction['type'])
```

Each page is a list of rows. Use this form for a long history, so that you do not hold all of it
in memory.

## Available Methods

| Method | Rows per page |
|---|---|
| `client.market.ohlc_paged` | Up to 1,000 |
| `client.market.funding_rate_history_paged` | Up to 100 |
| `client.account.transactions.user_transactions_paged` | Up to 1,000 |
| `client.account.transactions.market_user_transactions_paged` | Up to 1,000 |
| `client.account.transactions.crypto_deposits_paged` | Up to 1,000 |
| `client.derivatives.position_history_paged` | Up to 1,000 |
| `client.derivatives.market_position_history_paged` | Up to 1,000 |
| `client.derivatives.position_settlement_transactions_paged` | Up to 1,000 |
| `client.derivatives.position_settlement_transaction_paged` | Up to 1,000 |
| `client.earn.transactions_paged` | Up to 1,000 |
| `client.travel_rule.xpub_registrations_paged` | Up to 1,000 |

`limit` sets the size of each page, not the total. Most methods return 100 rows by default, so
a higher `limit` needs fewer requests.

## Order Of The Rows

- **Candles and funding rates** are read backwards in time. The first page is the newest, and
  the rows inside each page go from oldest to newest. Sort them if you need one order.
- **The other methods** skip the rows already read. If a new row arrives while you read newest
  first, a row can come twice. Use `sort='asc'` where the method has it, or drop repeated IDs.
- Skipping stops at 200,000 rows. If the method has `since_id`, you can go further: call it
  without `_paged`, with `sort='asc'` where it has it, and pass the last ID you have as
  `since_id`.

## Without A Paged Method

`client.derivatives.market_trade_history` has no `_paged` form. Continue from the last trade you
have, which comes back as well:

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  seen: set[str] = set()
  after_id: str | None = None
  while True:
    trades = await client.derivatives.market_trade_history(
      market_symbol='btcusd-perp',
      after_id=after_id,
      sort='asc',
      limit=1000,
    )
    new = [trade for trade in trades if trade['trade_id'] not in seen]
    if not new:
      break
    for trade in new:
      seen.add(trade['trade_id'])
      print(trade['trade_id'], trade['price'], trade['amount'])
    after_id = new[-1]['trade_id']
```

`client.wallet.withdrawals.withdrawal_requests` takes `limit` and `offset`. Give both, or
neither.
