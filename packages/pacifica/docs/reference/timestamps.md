# Timestamps

Every timestamp is a timezone-aware UTC `datetime`, in responses and streams alike. The client
converts Pacifica's own format, which is epoch milliseconds almost everywhere.

## Responses

```python
from typed_pacifica import Pacifica

async with Pacifica.new(public=True) as client:
  book = await client.markets.orderbook('BTC')
  print(book['t'])  # datetime
```

With `validate=False` you get Pacifica's raw value instead, such as `1766505600000`.

## Requests

Time parameters and order expiries take a `datetime`:

```python
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typed_pacifica import Pacifica

async with Pacifica.new() as client:
  now = datetime.now(timezone.utc)
  candles = await client.markets.candles(
    'BTC', interval='5m', start_time=now - timedelta(hours=6), end_time=now
  )
  await client.orders.create_limit({
    'symbol': 'BTC',
    'side': 'bid',
    'price': Decimal('40000'),
    'amount': Decimal('0.001'),
    'tif': 'GTC',
    'reduce_only': False,
    'order_expiry': now + timedelta(hours=1),
  })
```

Give the `datetime` a timezone. Without one, Python reads it as your computer's local time.

## Signed Requests

The client adds the signing time from your computer's clock. Pacifica accepts the request for 30
seconds after it, so keep the clock in sync.
