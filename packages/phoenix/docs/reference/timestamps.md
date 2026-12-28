# Timestamps

Every timestamp the client returns is a timezone-aware UTC `datetime`, and every timestamp
parameter takes a `datetime`. Phoenix mixes epoch seconds, epoch milliseconds and ISO 8601; the
client converts each field. Names such as `timestamp_ms` are Phoenix's own: the value is a
`datetime` there too.

```python
from datetime import datetime, timedelta, timezone
from typed_phoenix import Phoenix

async with Phoenix.new(public=True) as client:
  now = datetime.now(timezone.utc)
  history = await client.exchange.funding_rate_history('SOL', start_time=now - timedelta(days=1))
  print(history['rates'][-1]['timestamp'].isoformat())
```

Pass timezone-aware datetimes. A naive one is read as your machine's local time where Phoenix takes
an epoch, and as UTC where it takes ISO 8601 (`stats_history`, `sampled_stats_history`,
`price_history` and `notifications.ack_up_to`).

The archive takes a `date`, which is a day in UTC.

## Slots

The chain counts time in slots, of about 0.4 seconds. Many replies carry a `slot`, which orders
events better than their timestamps, since those are to the second. `last_valid_slot` of an order and `interval` of a TWAP
are in slots.

## Raw Helpers

`typed_phoenix.core` exports the converters the client uses: `timestamp_millis`,
`timestamp_seconds`, `timestamp_iso` and `date_iso`, each with `parse` and `dump`.

```python
from datetime import datetime, timezone
from typed_phoenix.core import timestamp_millis

wire = timestamp_millis.dump(datetime.now(timezone.utc))  # int, epoch milliseconds
back = timestamp_millis.parse(wire)
```
