# Error Handling

Every exception derives from `typed_ondo_perps.Error` and is importable from `typed_ondo_perps`.
`AuthError`, `BadRequest` and `RateLimited` are kinds of `ApiError`, so catch them first.

| Exception | Raised when |
| --- | --- |
| `AuthError` | the key, its permissions or its signature were refused, or the account may not do this (HTTP `401` or `403`); also when the client has no credentials for the call, before anything is sent |
| `RateLimited` | too many requests (`429`) |
| `BadRequest` | Ondo Perps refused the request: unknown market, wrong price step, not enough funds, order not found; also when the request has an unknown field or a wrong value, and was not sent |
| `ApiError` | Ondo Perps failed while handling the request (`5xx`), or something in between answered instead, such as a proxy |
| `NetworkError` | the connection failed, timed out or dropped |
| `ValidationError` | the response did not match its declared type |

`ApiError` and its kinds have a `code`: Ondo Perps' own, such as `'insufficient_funds'` or
`'post_only_has_match'`. The
[API guide](https://docs.ondoperps.xyz/api-reference/spot-api-guide#9-pagination-and-rest-errors) lists
the common ones. It is `None` when the reply had none.

```python
from decimal import Decimal
from typed_ondo_perps import AuthError, BadRequest, OndoPerps, RateLimited

async with OndoPerps.new(sandbox=True) as client:
  try:
    await client.orders.create({
      'type': 'market', 'market': 'XAU-USD.P', 'side': 'buy', 'size': Decimal('0.01')
    })
  except AuthError as error:
    print('check the key and its permissions:', error)
  except RateLimited:
    print('slow down')
  except BadRequest as error:
    print('refused:', error.code, error)
```

The client never retries.

## Orders With An Unknown Outcome

After some errors, an order may or may not have been placed:

| Exception | Was the order placed? |
| --- | --- |
| `BadRequest`, `AuthError`, `RateLimited` | no |
| `NetworkError` with `sent` equal to `False` | no, the request never left |
| any other `NetworkError` | unknown |
| `ApiError`, other than the three above | unknown, such as code `unknown_outcome` |
| `ValidationError` | almost certainly yes: Ondo Perps accepted it, but the reply could not be read |

Do not send the order again before you know. Look it up by the `clientOrderId` you gave it. With
`rejectAfter`, an order that has not reached the book by then never will, so wait until after it before
you decide it was not placed:

```python
import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4
from typed_ondo_perps import (
  ApiError,
  AuthError,
  BadRequest,
  NetworkError,
  OndoPerps,
  RateLimited,
  ValidationError,
)

async with OndoPerps.new(sandbox=True) as client:
  client_order_id = uuid4().hex
  try:
    await client.orders.create({
      'type': 'limit',
      'market': 'XAU-USD.P',
      'side': 'buy',
      'price': Decimal('3500'),
      'size': Decimal('0.01'),
      'clientOrderId': client_order_id,
      'rejectAfter': datetime.now(timezone.utc) + timedelta(seconds=5),
    })
  except (BadRequest, AuthError, RateLimited):
    raise  # not placed
  except (ApiError, NetworkError, ValidationError):
    await asyncio.sleep(10)
    try:
      order = await client.orders.get(f'client:{client_order_id}')
      print('placed:', order['status'], order['filledSize'])
    except BadRequest as error:
      print('not placed:', error.code)  # order_not_found
```

The same errors leave other calls unknown too:

- Cancels: read the order again, or cancel again.
- Amends: read the order again. Its `version` went up if the amend was made.
- Withdrawals and transfers: check `client.wallet.withdrawals()`, `client.spot.balances.transfers()` and
  the balances before you repeat one.

A batch raises only when it fails as a whole. Otherwise each order's own error is in `failedOrders` or
`failedCancels`. There too, an `errorCode` of `unknown_outcome` means that it may have been placed.

## Streams

A refused subscription raises `BadRequest`, or `AuthError` if it needs a login. A dropped connection
raises `NetworkError` in every open stream. See
[Reconnecting](../how-to/listen-to-live-streams.md#reconnecting).

## Validation

Responses are validated by default. To get the raw payload instead, pass `validate=False` to one call
or to `OndoPerps.new(...)`.
