# Numbers & Empty Values

## Numbers

OKX sends numbers as text, and the client returns them as `Decimal`, so no precision is lost. In requests, pass a `Decimal` or a string:

```python
from decimal import Decimal

from typed_okx import OKX

async with OKX.new() as client:
  size = await client.account.max_size(
    inst_id='BTC-USDT', td_mode='cash', px=Decimal('40000')
  )
  print(size)
```

Do not pass a `float`: the type checker rejects it.

The only `float` values in responses are the four stablecoin quotas of `client.funding.currencies`, such as `stablecoinDailyQuota`. OKX sends them as JSON numbers and does not document them.

## Empty Strings

When a number or a time does not apply, OKX sends an empty string instead of leaving the field out. The client keeps it, and the type says so: `Decimal | Literal['']`. It never becomes `None` or `0`.

Compare with `''` before using the value. The type checker then knows that it is a `Decimal`:

```python
from typed_okx import OKX

async with OKX.new() as client:
  for order in await client.trade.orders_pending():
    if order['px'] != '':
      print(order['ordId'], order['px'] * order['sz'])
```

Avoid `if order['px']:`, which also skips a real zero.

Some fields can also be missing from the response, depending on the site or the instrument. Their type is `NotRequired`, so read them with `.get(...)`. The [binary interface](../how-to/use-the-binary-interface.md) leaves out every field without a value, instead of sending an empty string.

## Codes

OKX uses digits as codes for many states and types, such as `'2'` for a successful deposit. They stay as strings, and the documentation of each field explains them, so your editor shows it.

## Lists Of One

Most methods return a list even when there is one result, as OKX does. Take `[0]` for a ticker, a balance or a placed order.

## Without Validation

With `validate=False`, in `OKX.new(...)` or in one call, responses are returned as OKX sent them: numbers and timestamps stay as strings, although the types still say `Decimal` and `datetime`.
