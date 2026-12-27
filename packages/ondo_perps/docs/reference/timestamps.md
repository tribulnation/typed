# Timestamps

Every timestamp is a timezone-aware UTC `datetime`, in requests, responses and streams alike. The
client converts the formats Ondo Perps uses: RFC 3339 text, and epoch seconds or milliseconds.

## Responses

```python
from typed_ondo_perps import OndoPerps

async with OndoPerps.new(public=True) as client:
  trades = await client.market_data.trades(market='XAU-USD.P', limit=1)
  print(trades['result'][0]['time'])  # datetime
```

With `validate=False` you get the venue's raw value instead, such as `'2026-12-26T22:13:31.275Z'`.

## Requests

```python
from datetime import datetime, timedelta, timezone
from typed_ondo_perps import OndoPerps

async with OndoPerps.new() as client:
  now = datetime.now(timezone.utc)
  candles = await client.market_data.candles(
    market='XAU-USD.P', resolution='5', from_=now - timedelta(hours=6), to=now
  )
  fills = await client.fills.list(start_time=now - timedelta(days=1), end_time=now)
```

Give the `datetime` a timezone. Without one, Python reads it as your computer's local time.

## Signed Requests

The client signs each request with the time on your computer's clock. Ondo Perps refuses one that is
more than 10 seconds old, or more than 1 second ahead of its own clock, with code `timestamp_too_far`.
Keep the clock in sync.
