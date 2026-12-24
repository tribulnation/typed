# Error Handling

Every exception derives from `typed_pacifica.Error` and is importable from `typed_pacifica`.
`AuthError`, `BadRequest` and `RateLimited` are kinds of `ApiError`, so catch them first.

| Exception | Raised when |
| --- | --- |
| `AuthError` | the signature or key was refused, or the account may not do this (HTTP `401` or `403`, which Pacifica also sends to restricted regions and to accounts that never deposited); also when the client has no account or key for the call |
| `RateLimited` | too many requests (`429`) |
| `BadRequest` | Pacifica refused the request: unknown market, wrong tick size, not enough balance, order not found; also when the request has an unknown field or a wrong value, and was not sent |
| `ApiError` | Pacifica failed while handling the request (`5xx`, `408`, or an internal error code), or something in between answered instead, such as a proxy |
| `NetworkError` | the connection failed, timed out or dropped |
| `ValidationError` | the response did not match its declared type |

`ApiError` and its kinds have a `code`: Pacifica's [error
code](https://docs.pacifica.fi/api-documentation/api/error-codes), such as `5` for
`INSUFFICIENT_BALANCE`, or its `error_id`, such as `'signature_expired'`. It is `None` when the
reply did not have both, as one from a proxy. Over the WebSocket it is the WebSocket error code, or
the `error_id` of a refusal such as `'insufficient_balance'`.

```python
from decimal import Decimal
from typed_pacifica import AuthError, BadRequest, Pacifica, RateLimited

async with Pacifica.new() as client:
  try:
    await client.orders.create_market({
      'symbol': 'BTC',
      'side': 'bid',
      'amount': Decimal('0.001'),
      'slippage_percent': Decimal('0.5'),
      'reduce_only': False,
    })
  except AuthError as error:
    print('check the account and key:', error)
  except RateLimited:
    print('slow down')
  except BadRequest as error:
    print('refused:', error.code, error)
```

The client never retries. A signed request is valid for 30 seconds from the time on your computer's
clock. If the clock is more than 30 seconds slow, requests fail with `signature_expired`. If it is
fast, they stay valid for that much longer; Pacifica accepts up to 5 minutes.

## Orders With An Unknown Outcome

After some errors, an order may or may not have been placed:

| Exception | Was the order placed? |
| --- | --- |
| `BadRequest`, `AuthError`, `RateLimited` | no |
| `NetworkError` with `sent` equal to `False` | no, the request never left |
| any other `NetworkError` | unknown |
| `ApiError`, other than the three above | unknown, also when a proxy answered: the order may have reached Pacifica |
| `ValidationError` | almost certainly yes: Pacifica accepted it, but the reply could not be read |

Do not send the order again before you know. Look it up by the `client_order_id` you gave it. An
unprocessed request can still run until its 30 seconds are over, so wait that long before you decide
it was not placed, and longer if your computer's clock may be fast:

```python
import asyncio
from decimal import Decimal
from uuid import uuid4
from typed_pacifica import (
  ApiError,
  AuthError,
  BadRequest,
  NetworkError,
  Pacifica,
  RateLimited,
  ValidationError,
)

async with Pacifica.new() as client:
  client_order_id = str(uuid4())
  try:
    await client.orders.create_limit({
      'symbol': 'BTC',
      'side': 'bid',
      'price': Decimal('40000'),
      'amount': Decimal('0.001'),
      'tif': 'GTC',
      'reduce_only': False,
      'client_order_id': client_order_id,
    })
  except (BadRequest, AuthError, RateLimited):
    raise  # not placed
  except (ApiError, NetworkError, ValidationError):
    await asyncio.sleep(35)
    history = await client.orders.history(limit=100)
    placed = [
      order for order in history['data'] if order['client_order_id'] == client_order_id
    ]
    print(placed[0]['order_status'] if placed else 'not placed')
```

`orders.history` lists open and closed orders, newest first. If the account places more than 100
orders in that time, read more pages with `history_paged`.

The same errors leave other signed calls unknown too:

- Cancels: look at `client.orders.open()`, or cancel again.
- Withdrawals: retry with the same `idempotency_key`; Pacifica returns the first result
  ([Withdraw & Transfer](../how-to/withdraw-and-transfer.md)).
- Transfers: retry with the same `idempotency_key`. A `BadRequest` for a duplicate key means
  Pacifica already received the first one: check the balances instead of sending a new key.
- Vault withdrawals and Print orders: retry with the same `idempotency_key`. A `BadRequest` for a
  duplicate key means Pacifica already received the first one. Without a key, compare
  `client.account.info(full=True)` with the balances from before.
- Order strategies: there is no key to retry with. Once the 30 seconds are over, look for it in
  `client.order_strategies.open()` and `client.order_strategies.history()`.
- TWAP orders: some plain refusals also arrive as `ApiError`, with code `0`. Check
  `client.twap.open()`.

A batch raises only when it fails as a whole. Otherwise each action's own error is in `results`.

## Streams

A dropped connection raises `NetworkError` in every open stream. See
[Reconnecting](../how-to/listen-to-live-streams.md#reconnecting).

## Validation

Responses are validated by default. To get the raw payload instead, pass `validate=False` to one call
or to `Pacifica.new(...)`.
