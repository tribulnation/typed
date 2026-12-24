# Timestamps

Every timestamp is a `datetime`, in requests and in responses. The client converts it to and from
what BingX uses.

## Requests

```python
from datetime import datetime, timedelta, timezone

from typed_bingx import BingX

async with BingX.new(public=True) as client:
  end = datetime.now(timezone.utc)
  rates = await client.swap.market.funding_rate(
    'BTC-USDT', start_time=end - timedelta(days=3), end_time=end
  )
  if rates:
    print(rates[0]['fundingTime'])
```

Use a `datetime` with a timezone. One without it is read as the local time of your computer.

## Responses

BingX sends most timestamps as Unix milliseconds, a few as Unix seconds and some as ISO 8601 text.
All of them arrive as a `datetime` with a timezone. It is UTC, except where BingX's text has
another offset: announcements use `+08:00`.

- Where BingX has no date, some fields are 1970, such as `offTime` in
  `client.swap.market.contracts`.
- With `validate=False`, responses are not converted: timestamps stay as BingX sent them.

## Days In Candles

Over HTTP, candles of a day or more start at 00:00 UTC on perpetuals, and at 00:00 UTC+8 on spot.
Pass `time_zone` (`timezone` on Coin-M) to change it: `0` for UTC or `8` for UTC+8.

## Durations

`time_out` of `cancel_all_after` is an integer, in seconds.

## Raw Helpers

`typed_bingx.core` has the converters, for values that you handle yourself:

```python
from datetime import datetime, timezone

from typed_bingx.core import timestamp_millis

millis = timestamp_millis.dump(datetime(2026, 12, 1, tzinfo=timezone.utc))
print(millis, timestamp_millis.parse(millis))
```

`timestamp_seconds` and `timestamp_iso` work the same way.
