# Timestamps

Every timestamp is a `datetime` in UTC, in requests and responses:

```python
from datetime import datetime, timezone
from typed_variational import Variational

async with Variational.new(environment='testnet') as client:
  page = await client.fills.list(start=datetime(2026, 12, 1, tzinfo=timezone.utc))
  for fill in page['results']:
    print(fill['created_at'].isoformat())
```

Pass aware `datetime`s: Python reads one without a time zone as your computer's local time.

With `validate=False`, responses keep Variational's own values: milliseconds since 1970 in the trading API, and, in `legacy.stats`, seconds for `next_timestamp` and ISO 8601 text for `updated_at`.
