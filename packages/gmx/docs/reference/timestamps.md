# Timestamps

Every timestamp the client returns is a timezone-aware UTC `datetime`, whatever GMX sends. Every
timestamp parameter takes a `datetime`, converted for you. The only exceptions are in
[indexer filters](#indexer-filters).

## Wire Formats

| Format | Where |
| - | - |
| Epoch seconds | `contracts`, `indexer`, most of `api` and `oracle` |
| Epoch milliseconds | `streams`, `api.prices.ohlcv`, `api.markets.candles`, some update times |
| ISO 8601 | The times of `api.orders.txns.status` and of listings |

## Common Patterns

```python
from datetime import datetime, timedelta, timezone
from typed_gmx import GMX

async with GMX.new(public=True) as client:
  since = datetime.now(timezone.utc) - timedelta(hours=6)
  candles = await client.api.prices.ohlcv('ETH', timeframe='5m', since=since)
  print(candles[0]['timestamp'].isoformat())
```

Pass timezone-aware datetimes. A naive one is read as your machine's local time.

GMX sends 0 for "never" or "none", and it decodes as `1970-01-01T00:00:00+00:00`: an order's
`validFromTime` when it can execute at once, `pendingEffectiveAt` without a pending change, a
subaccount's `expiresAt` without an approval.

Contract calls take `0` for `validFromTime` as well as a `datetime`.

## Indexer Filters

The `where` of an indexer table is sent as you write it, so a time in it is an integer in epoch
seconds:

```python
from datetime import datetime, timedelta, timezone
from typed_gmx import GMX

async with GMX.new(public=True) as client:
  hour_ago = datetime.now(timezone.utc) - timedelta(hours=1)
  rows = await client.indexer.trade_action({'timestamp': {'_gte': int(hour_ago.timestamp())}}, limit=5)
```

The same goes for `resolvers.trade_actions` and the raw `query`. The other calculated queries take
a `datetime`.

## Raw Helpers

`typed_gmx.core` exports the converters the client uses, for values you handle yourself:
`timestamp_seconds`, `timestamp_millis` and `timestamp_iso`, each with `parse` (wire value to
`datetime`) and `dump` (`datetime` to wire value).

```python
from datetime import datetime, timezone
from typed_gmx.core import timestamp_seconds

now = datetime.now(timezone.utc)
wire = timestamp_seconds.dump(now)    # int, epoch seconds
back = timestamp_seconds.parse(wire)  # a UTC datetime, to the second
```
