# Timestamps

Every time is a `datetime` with a time zone, in requests and responses. Backpack itself mixes
seconds, milliseconds, microseconds and text, and the client converts them all.

```python
from datetime import datetime, timedelta, timezone
from typed_backpack import Backpack

async with Backpack.new(public=True) as client:
  end = datetime.now(timezone.utc)
  candles = await client.markets.klines(
    'SOL_USDC_PERP', interval='1m', start_time=end - timedelta(hours=1), end_time=end
  )
  print(candles[-1]['start'])
```

Backpack sends some times without a zone: they are UTC. Dates without a time, such as `exDate` of a
corporate action, are `date`.

With `validate=False`, times stay as Backpack sent them.
