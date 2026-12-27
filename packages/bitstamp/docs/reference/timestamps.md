# Timestamps

The client takes and returns `datetime` objects. It converts them to and from the format that each endpoint uses, so you rarely need to know the unit.

## Passing Times

Pass a `datetime` with a time zone:

```python
from datetime import datetime, timedelta, timezone
from typed_bitstamp import Bitstamp

async with Bitstamp.new(public=True) as client:
  now = datetime.now(timezone.utc)
  candles = await client.market.ohlc(
    'btcusd',
    step=3600,
    limit=24,
    end=now - timedelta(days=1),
  )
```

**A `datetime` without a time zone is read as the local time of your computer**, as Python does. Always give one to avoid surprises.

Most endpoints take seconds, so fractions of a second are dropped. The `expire_time` of an order takes milliseconds.

## Reading Times

Validated responses hold `datetime` objects with a time zone: UTC, unless Bitstamp sends another offset.

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new(public=True) as client:
  book = await client.market.order_book('btcusd')
  print(book['timestamp'])       # to the second
  print(book['microtimestamp'])  # to the microsecond
```

Bitstamp sends times in several formats:

| Format | Where, for example |
|---|---|
| Seconds | `timestamp` in tickers, order books and candles |
| Microseconds | `microtimestamp` in order books and streams, `time_opened` in positions |
| Text | `datetime` in orders and account transactions |

With `validate=False`, you get these raw values instead.

## Exception: Trades in Streams

In the `live_trades` streams, `timestamp` is a plain `int`. In the public one it is in seconds for spot markets and in milliseconds for perpetual futures. Use `microtimestamp`, which is always a `datetime`:

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new(public=True) as client:
  async with client.streams.public.live_trades('btcusd-perp') as trades:
    async for message in trades:
      print(message['data']['microtimestamp'], message['data']['price'])
```

## Raw Helpers

To convert raw values yourself, use the converters in `typed_bitstamp.core`:

```python
from datetime import datetime, timezone
from typed_bitstamp.core import timestamp_micros, timestamp_seconds

timestamp_seconds.dump(datetime(2026, 1, 1, tzinfo=timezone.utc))  # 1767225600
timestamp_micros.parse('1767225600000000')  # 2026-01-01 00:00:00+00:00
```

There are also `timestamp_millis`, `timestamp_iso` for text, and `date_iso` for dates without a time.
