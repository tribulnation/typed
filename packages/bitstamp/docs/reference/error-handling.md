# Error Handling

All the exceptions below can be imported from `typed_bitstamp`.

| Exception | Meaning |
|---|---|
| `NetworkError` | No connection, no reply in time, or a dropped connection |
| `ValidationError` | Bitstamp replied with something that does not match the documented type |
| `ApiError` | Bitstamp replied with an error |
| `BadRequest` | Bitstamp refused the request with an error code, such as for an invalid parameter or an unknown order |
| `AuthError` | Missing or rejected credentials, or a missing permission |
| `RateLimited` | Too many requests |
| `LogicError` | The client was used in a way that cannot work, such as streams in the sandbox |

`BadRequest`, `AuthError` and `RateLimited` are kinds of `ApiError`, so catch them first. All of them derive from `Error`.

A request that does not fit its type, such as one with a misspelled field or a number with too many digits, raises `BadRequest` before anything is sent. So does an empty, `.` or `..` value that is part of the URL path, such as the market in `cancel_market_orders`.

Except for HTTP 401 and 429, and 403 with a JSON body, an error reply without a code raises a plain `ApiError`. It may come from a proxy, so it does not prove that Bitstamp refused the request. Some public methods also answer an unknown market this way.

## Recommended Pattern

```python
from typed_bitstamp import (
  ApiError,
  AuthError,
  BadRequest,
  Bitstamp,
  NetworkError,
  RateLimited,
  ValidationError,
)

async with Bitstamp.new() as client:
  try:
    balances = await client.account.balances.account_balances()
  except RateLimited:
    ...  # wait before the next request
  except AuthError as error:
    print('Check the API key:', error.code)
  except BadRequest as error:
    print('Check the parameters:', error.code)
  except ApiError as error:
    print('Bitstamp failed:', error)
  except NetworkError:
    ...  # a read can be sent again
  except ValidationError as error:
    print('Unexpected response:', error)
```

`error.code` is Bitstamp's code as text, such as `400.009` or `API0001`, or `None` if it sent none. Printing the error shows the HTTP status and the whole response.

## An Order May Exist After an Error

These errors do not tell you whether Bitstamp carried out the request:

- `NetworkError`
- `ValidationError`
- an `ApiError` other than `BadRequest`, `AuthError` or `RateLimited`

After one of them, an order may have been placed, or even executed. **Do not send it again before you check.** The same goes for cancellations, withdrawals, transfers, Earn subscriptions and any other call that changes something.

Give each order its own `client_order_id`, so that you can look it up:

```python
from uuid import uuid4
from typed_bitstamp import (
  ApiError,
  AuthError,
  BadRequest,
  Bitstamp,
  NetworkError,
  RateLimited,
  ValidationError,
)

async with Bitstamp.new() as client:
  client_order_id = str(uuid4())
  print('Placing', client_order_id)  # keep it, to look the order up later
  try:
    await client.orders.buy_limit(
      market_symbol='btcusd',
      price='20000',
      amount='0.001',
      client_order_id=client_order_id,
    )
  except (BadRequest, AuthError, RateLimited):
    raise  # Bitstamp refused the order
  except (ApiError, NetworkError, ValidationError):
    order = await client.orders.order_status({'client_order_id': client_order_id})
    print('The order exists:', order['id'], order['status'])
```

- `order_status` raises `BadRequest` with code `404.002` if it does not find the order. The order may still be on its way, so look again after a moment before you decide that it was not placed.
- If the lookup keeps failing, check `open_orders` and your transactions.
- `open_orders` can be 10 seconds old. Prefer `order_status`.
- Code `500.016` means that Bitstamp timed out before it could confirm the order. The response includes the `order_id` to check.
- Do not rely on a repeated `client_order_id` being rejected: Bitstamp does not promise it.

## Streams

- A dropped connection raises `NetworkError` in every open stream. Subscribe again to continue: see [Async Usage](async-usage.md).
- A message that does not match its type raises `ValidationError` and ends the stream.
- A rejected subscription raises `AuthError` or `BadRequest`. Here `error.code` can be a number.
- An unknown market raises nothing: Bitstamp accepts the subscription and sends no messages.

## Good to Know

- The client never retries and never slows down by itself.
- An HTTP request fails with `NetworkError` when Bitstamp takes more than 5 seconds to connect or reply.
- `client.market.ticker` raises `ValidationError` for an unknown market, because Bitstamp answers with the tickers of all markets.

## Turning Validation Off

Pass `validate=False` to a call, or to `Bitstamp.new` for all of them:

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new(public=True, validate=False) as client:
  ticker = await client.market.ticker('btcusd')
```

You then get the response as Bitstamp sent it: many numbers and timestamps are text, whatever their types say.
