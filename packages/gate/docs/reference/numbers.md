# Numbers

Prices, sizes and amounts are `Decimal`, whether Gate sends them as text or as JSON numbers, so no precision is lost. In requests, pass a `Decimal` or a string:

```python
from decimal import Decimal

from typed_gate import Gate

async with Gate.new() as client:
  await client.futures.amend_order(order_id='t-myorder1', settle='usdt', price=Decimal('41000.5'))
```

Do not pass a `float`: the type checker rejects it.

## Futures Sizes

Sizes in `client.futures` and `client.delivery` are **numbers of contracts**, and one contract is `quanto_multiplier` coins. Contracts of type `inverse` report a multiplier of 0: their size is not an amount of coins. Some contracts can be traded in fractions, so sizes are `Decimal`, not `int`.

## Empty Values

When a number or a time does not apply, Gate sometimes sends an empty string. The client keeps it, and the type says so: `Decimal | Literal['']`. Compare with `''` before using the value:

```python
from typed_gate import Gate

async with Gate.new(public=True) as client:
  for ticker in await client.spot.tickers():
    if ticker['lowest_ask'] != '':
      print(ticker['currency_pair'], ticker['lowest_ask'])
```

Fields that Gate can leave out are `NotRequired`, so read them with `.get(...)`.

## Without Validation

With `validate=False`, in `Gate.new(...)` or in one call, answers are returned as Gate sent them: numbers and timestamps stay as strings or integers, although the types still say `Decimal` and `datetime`.
