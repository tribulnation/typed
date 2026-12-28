# Error Handling

Every call raises the same exceptions, importable from `typed_phoenix`:

| Exception | Raised when |
| - | - |
| `NetworkError` | No reply came, or a WebSocket dropped. A request that changes something may have run |
| `ValidationError` | A reply did not match its expected shape |
| `ApiError` | Phoenix or the node answered with an error (base class of the three below) |
| `BadRequest` | The request was refused as wrong, or was not sent because a field is wrong or a list is empty |
| `AuthError` | The key or the login is missing or was refused |
| `RateLimited` | Too many requests |
| `LogicError` | The client was used incorrectly, such as without an `rpc_url`, or with too many instructions for one transaction |

All of them derive from `Error`. The builders of `client.contract` raise `ValueError` for a price
off tick, a size off lot, a market that does not exist, or a wrong name such as `side='buy'`. So
does a call whose symbol or address goes into the URL, when it is empty.

## Recommended Pattern

```python
import asyncio
from typed_phoenix import ApiError, BadRequest, NetworkError, Phoenix, RateLimited

async with Phoenix.new(public=True) as client:
  try:
    book = await client.exchange.orderbook('SOL')
  except RateLimited as error:
    await asyncio.sleep(error.args[-1] or 2)  # the seconds Phoenix asks to wait, or None
  except BadRequest as error:
    print('refused:', error)  # such as a market that does not exist
  except (ApiError, NetworkError) as error:
    print('try again:', error)
```

An error of the REST API has the HTTP status and the reply as its `args`. `error.code` is
Phoenix's code when it sent one, such as `missing_bearer_token`, and `None` when it sent a sentence.

| Status | Exception |
| - | - |
| 401, 403, and 409 `authz_refresh_required` | `AuthError` |
| 429 | `RateLimited` |
| Any other 4XX but 408 | `BadRequest` |
| 408, 5XX | `ApiError` |

When a login expires, the client logs in again and repeats the call. You do not need to handle it.

## Transactions

`client.transactions` and `client.contract.views` raise the same exceptions for your node. When Phoenix's program refuses,
`error.code` is its error's name:

```python
from decimal import Decimal
from typed_phoenix import ApiError, Phoenix

async with Phoenix.new() as client:
  exchange = await client.exchange.get()
  order = client.contract.orders.place_limit(
    exchange, 'SOL', side='bid', price=Decimal('55.00'), size=Decimal(1_000)
  )
  try:
    signed = await client.transactions.sign(order)
  except ApiError as error:
    print(error.code)  # such as 'MarginInsufficient'
```

An error in `sign` means that nothing was sent. A `NetworkError` in `send_signed` means that the
outcome is unknown: never sign a replacement at that point. See
[When the Outcome Is Unknown](../how-to/sign-and-send-transactions.md#when-the-outcome-is-unknown).

A transaction that lands and fails is not an exception: `receipt.error` has the reason. One that
succeeds may still not have placed the order, sometimes with no event that says so. See
[Read What Happened](../how-to/place-and-manage-orders.md#read-what-happened).

## Rate Limits

Phoenix does not publish its limits. It gives higher ones to calls that carry a login, which the
client sends once it has logged in. A `RateLimited` from your node is the node's own limit.

## Timeouts

`Phoenix.new(timeout=5.0)` is in seconds, for each HTTP reply, WebSocket connection and
subscription. Running out raises `NetworkError`.

## Unexpected Replies

A `ValidationError` usually means that the API changed. Pass `validate=False` to one call, or to
`Phoenix.new`, to receive the data as it came.

After a call that submits something, such as `exchange.submit_register_trader`, it does not mean
that nothing happened: look for the transaction's receipt.
