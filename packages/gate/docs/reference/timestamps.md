# Timestamps

Timestamps are `datetime` objects, in requests and in answers. Gate mixes Unix seconds, milliseconds and microseconds, and the client converts each one.

```python
from datetime import datetime, timedelta, timezone

from typed_gate import Gate

async with Gate.new(public=True) as client:
  now = datetime.now(timezone.utc)
  for rate in await client.futures.funding_rate_history(
    'BTC_USDT', settle='usdt', from_=now - timedelta(days=1), to=now
  ):
    print(rate['t'].isoformat(), rate['r'])
```

- Use `datetime` objects with a timezone. Python treats one without it as local time, and so does the client.
- Answers are in UTC.
- With `validate=False`, timestamps stay as Gate sends them.

## Clock

Gate rejects requests signed more than a minute away from its own clock, with an `AuthError`. `client.spot.time()` returns Gate's time, to compare it with yours.
