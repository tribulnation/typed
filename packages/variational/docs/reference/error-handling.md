# Error Handling

Every exception derives from `typed_variational.Error` and is importable from `typed_variational`. `AuthError`, `BadRequest` and `RateLimited` are kinds of `ApiError`, so catch them first.

| Exception | Raised when |
| --- | --- |
| `AuthError` | the API key, its signature or its scope was refused; also when the client has no key |
| `RateLimited` | too many requests |
| `BadRequest` | Variational refused the request; also when it has an unknown or missing field, and was not sent |
| `ApiError` | Variational failed while handling the request, or something in between answered instead, such as a proxy |
| `NetworkError` | the connection failed, timed out or dropped |
| `ValidationError` | the response did not match its declared type |

`ApiError` and its kinds have a `code`: Variational's [error code](https://docs.variational.io/api-specification/errors-and-retries), such as `'order_not_found'`. It is `None` when the reply had none.

```python
from decimal import Decimal
from typed_variational import AuthError, BadRequest, RateLimited, Variational

async with Variational.new(environment='testnet') as client:
  try:
    await client.orders.place({
      'type': 'market',
      'symbol': 'BTC-PERP',
      'side': 'buy',
      'size': Decimal('0.01'),
      'max_slippage': Decimal('0.01'),
      'client_order_id': 'my-bot:0001',
    })
  except AuthError as error:
    print('check the key:', error.code)
  except RateLimited:
    print('slow down')
  except BadRequest as error:
    print('refused:', error.code, error)
```

An accepted order can still be rejected afterwards. That raises nothing: [read the order](../how-to/place-and-manage-orders.md#see-whether-it-filled).

## Orders With An Unknown Outcome

| Exception | Was the order placed? |
| --- | --- |
| `BadRequest`, `AuthError`, `RateLimited` | no |
| `ApiError`, other than the three above | treat it as unknown |
| `NetworkError` | unknown, unless its `sent` is `False`: then no |
| `ValidationError` | almost certainly yes, but the reply could not be read |

The exception is `BadRequest` with code `'duplicate_client_order_id'`: an order with that id was already placed.

So give every order a `client_order_id`. If the outcome is unknown, place the same order again: if the first one got through, the second is refused as a duplicate.

```python
import asyncio
from decimal import Decimal
from uuid import uuid4
from typed_variational import (
  ApiError,
  AuthError,
  BadRequest,
  NetworkError,
  RateLimited,
  Variational,
)
from typed_variational.orders.place import MarketOrder

async with Variational.new(environment='testnet') as client:
  order: MarketOrder = {
    'type': 'market',
    'symbol': 'BTC-PERP',
    'side': 'buy',
    'size': Decimal('0.01'),
    'max_slippage': Decimal('0.01'),
    'client_order_id': str(uuid4()),
  }
  try:
    await client.orders.place(order)
  except (AuthError, BadRequest, RateLimited):
    raise  # not placed
  except (ApiError, NetworkError) as error:
    reply = error.args[-1]
    wait = reply.get('retry_after_ms') if isinstance(reply, dict) else None
    await asyncio.sleep((wait or 1000) / 1000)
    try:
      await client.orders.place(order)
    except BadRequest as error:
      if error.code != 'duplicate_client_order_id':
        raise
      # the first one got through
```

A cancellation is safe to repeat. After an unknown `cancel_batch`, look at `client.orders.list()`.

## Rate Limits

You have 60 a minute for the trading API, shared by all keys of your account, and also per IP address. Most calls cost 1. `account.summary`, `account.positions` and `account.position` cost 2, and `ticker.list` and `info.openapi` cost 5. What you spend comes back over the next one to two minutes. **Variational bans clients that keep going over the limit**, which also stops them from cancelling orders. On `RateLimited`, stop and wait. It also limits failed requests, so do not repeat one that keeps being refused. The client never retries on its own.

The reply says how long to wait, and is the exception's second argument:

```python
import asyncio
from typed_variational import RateLimited, Variational

async with Variational.new(environment='testnet') as client:
  try:
    await client.ticker.list()
  except RateLimited as error:
    _, reply = error.args
    await asyncio.sleep((reply.get('retry_after_ms') or 60_000) / 1000)
```
