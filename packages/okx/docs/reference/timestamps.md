# Timestamps

Timestamps are `datetime` objects, in requests and in responses. OKX uses Unix milliseconds, or microseconds in the [binary interface](../how-to/use-the-binary-interface.md), and the client converts them.

## Requests

```python
from datetime import datetime, timedelta, timezone

from typed_okx import OKX

async with OKX.new(public=True) as client:
  yesterday = datetime.now(timezone.utc) - timedelta(days=1)
  candles = await client.market.candles_history('BTC-USDT', bar='1H', after=yesterday)
  print(candles[0][0])
```

Use `datetime` objects with a timezone. Python treats one without it as local time, and so does the client.

## Responses

Response timestamps are in UTC. One that does not apply is an empty string, so compare it first:

```python
from typed_okx import OKX

async with OKX.new(public=True) as client:
  for future in await client.public.instruments('FUTURES'):
    if future['expTime'] != '':
      print(future['instId'], future['expTime'].isoformat())
```

With `validate=False`, timestamps stay as OKX sends them: strings of milliseconds, or integers of microseconds in the binary interface. The times of `public.corporate_actions` are ISO 8601 text.

## Exceptions

- `market.trades_history` takes a trade identifier or a time in `after`, so it is a string. For a time, convert it and pass `type='2'`:

  ```python
  from datetime import datetime, timezone

  from typed_okx import OKX
  from typed_okx.core import timestamp_millis

  async with OKX.new(public=True) as client:
    time = timestamp_millis.dump(datetime(2026, 12, 1, tzinfo=timezone.utc))
    print(await client.market.trades_history(inst_id='BTC-USDT', type='2', after=time))
  ```

- `funding.bills_history` takes a `datetime`, or a bill identifier with `paging_type='2'`.
- The download links of `client.broker` take days as text: `YYYYMMDD`.
- Option expiries are dates as text: `YYMMDD` in `public.option_summary`, and `YYYYMMDD` in `statistics.option_open_interest_volume_by_strike`.

## Clock

OKX rejects requests signed more than 30 seconds away from its own clock, with an `AuthError`. `client.public.time()` returns OKX's time, to compare it with yours.
