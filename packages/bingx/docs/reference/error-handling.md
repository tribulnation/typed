# Error Handling

Every exception can be imported from `typed_bingx`, and derives from `typed_bingx.Error`.

| Exception | Raised when |
|---|---|
| `AuthError` | A credential is missing, or BingX rejected the key, its signature, its permissions or your IP address. Also for a private call that demo trading does not have |
| `RateLimited` | You sent too many requests |
| `BadRequest` | BingX refused the request: it is not valid, or your account or the market does not allow it, such as when your margin is not enough. If it does not match its type, the client raises it and sends nothing |
| `ApiError` | BingX answered with any other error. The three above are subclasses of it |
| `ValidationError` | The response does not match its type |
| `NetworkError` | The connection failed, dropped or timed out |

`ApiError.code` is BingX's [error code](https://developers.bingx.com/api-docs/en?view=docs&id=error-codes),
an integer, or the HTTP status if BingX sent none. It is `None` if the client raised the error
without sending anything, or if the reply was an HTTP 204.

## Recommended Pattern

Catch the subclasses before `ApiError`:

```python
from typed_bingx import (
  ApiError,
  AuthError,
  BadRequest,
  BingX,
  NetworkError,
  RateLimited,
  ValidationError,
)

async with BingX.new(demo=True) as client:
  try:
    print(await client.swap.account.balance())
  except AuthError as e:
    print('Check the key and its permissions:', e)
  except RateLimited as e:
    print('Wait before you call again:', e)
  except BadRequest as e:
    print('Fix the request:', e)
  except ApiError as e:
    print('BingX failed:', e.code, e)
  except ValidationError as e:
    print('The response has another shape:', e)
  except NetworkError as e:
    print('No reply:', e)
```

## When an Order May Have Been Placed

`BadRequest`, `AuthError` and `RateLimited` mean that the order was refused.

After any of the errors below, the order may have been placed. Query it by its `clientOrderId` before
you send it again:

- `NetworkError`: no reply arrived.
- `ValidationError`: BingX accepted the request, but its reply has another shape.
- A plain `ApiError`, not one of its subclasses. It covers BingX being busy or timing out, and an HTTP
  error without a code of BingX, such as a 5xx or a proxy's 408. It also covers codes that do not say
  whether anything was executed, so the order may well not exist.

```python
from decimal import Decimal
from uuid import uuid4

from typed_bingx import (
  ApiError,
  AuthError,
  BadRequest,
  BingX,
  NetworkError,
  RateLimited,
  ValidationError,
)

async with BingX.new(demo=True) as client:
  mode = await client.swap.trade.position_mode()
  client_order_id = uuid4().hex
  try:
    await client.swap.trade.place_order(
      {
        'symbol': 'BTC-USDT',
        'type': 'MARKET',
        'side': 'BUY',
        'positionSide': 'LONG' if mode['dualSidePosition'] else 'BOTH',
        'quantity': Decimal('0.001'),
        'clientOrderId': client_order_id,
      }
    )
  except (AuthError, BadRequest, RateLimited):
    raise  # refused
  except (ApiError, NetworkError, ValidationError):
    try:
      found = await client.swap.trade.order_detail(
        symbol='BTC-USDT', client_order_id=client_order_id
      )
      print('Placed:', found['order']['orderId'], found['order']['status'])
    except BadRequest as not_found:
      print('BingX did not return it:', not_found)
```

**A `BadRequest` from `order_detail` does not prove that there is no order.** It also has other causes,
such as a wrong clock. And on demo, an order that had just been cancelled was "not exist" there for more
than 6 seconds, and was missing from `all_orders` too. So wait some seconds, and check `open_orders`,
`all_orders` and your positions (on spot, your balances) before you send the order again. If it is still
unclear, do not send it.

**Use a new `clientOrderId` for each order.** On USDT-M demo trading, BingX answered a repeated
one with the first order, even if that was cancelled or filled, and placed nothing. The reply showed the
price of the repetition, not the one of the open order. If BingX refuses a repeated one instead, the first
order may be open, so that is a plain `ApiError`.

**Do not ask in a fast loop.** After 20 answers of "order not exist" in 8 minutes, BingX blocks
`order_detail` with a `RateLimited` until those 8 minutes pass.
BingX does the same with other repeated errors, in some calls after 10 in 15 minutes.

On USDT-M perpetuals only `LIMIT` and `MARKET` orders have a `clientOrderId`. Look for the other types
with `client.swap.trade.all_orders`. On spot you set it as `newClientOrderId`, and it only finds
orders of the last 2 hours.

Cancellations, transfers, withdrawals and changes of settings can also have happened after one of these
errors.

## Batches That Partly Fail

If one order of a batch is refused, BingX still places the others and answers with an error. The
client raises a plain `ApiError`, never `BadRequest`, and the whole reply is in `args[2]`. **The
orders listed there are live.**

```python
from decimal import Decimal
from uuid import uuid4

from typed_bingx import ApiError, BingX

async with BingX.new(demo=True) as client:
  mode = await client.swap.trade.position_mode()
  position_side = 'LONG' if mode['dualSidePosition'] else 'BOTH'
  best = (await client.swap.market.book_ticker('BTC-USDT'))['book_ticker']
  price = (best['bid_price'] * Decimal('0.95')).quantize(Decimal('1'))
  try:
    await client.swap.trade.batch_orders(
      [
        {
          'symbol': 'BTC-USDT',
          'type': 'LIMIT',
          'side': 'BUY',
          'positionSide': position_side,
          'quantity': quantity,
          'price': price,
          'clientOrderId': uuid4().hex,
        }
        # The second order is under the minimum size, to make it fail.
        for quantity in (Decimal('0.001'), Decimal('0.00000001'))
      ]
    )
  except ApiError as e:
    if len(e.args) > 2:
      for order in e.args[2]['data']['orders']:
        print('Placed:', order['orderId'], order['clientOrderId'])
    raise
```

If BingX refused every order, `args[2]` is missing and the error has its usual type. **A missing
`args[2]` does not always mean that nothing was placed:** after a `NetworkError`, a
`ValidationError` or a plain `ApiError`, query the orders by `clientOrderId` before you send
them again.

This was seen on USDT-M perpetuals, on demo trading. On spot it has not been checked: a batch can
also succeed with failed orders in it, so check the `status` and `msg` of each, and after any error
look at `open_orders` and `order_history`. Coin-M perpetuals have no batches.

## Cancelling Batches And Replacing Orders

On USDT-M perpetuals these succeed even when an item fails. Check `failed`, or `cancelResult` and
`replaceResult`, in the response:

- The old order can be gone without a new one.
- With `ALLOW_FAILURE`, both orders can be open.
- With `STOP_ON_FAILURE`, replacing a single order raises if its cancel fails.

After any error of `cancel_replace` or `cancel_replace_orders`, `BadRequest` included, check both orders:
the old one may already be cancelled. `reverse_position` also does two things: after any error, check if
your position was closed without the opposite one.

On spot, check `cancelResult` and `openResult`. Each is a dict with a `result`, or text such as
`SUCCESS`, and `openResult` can come as `newOrderResult`. After any error there, `BadRequest` included,
check both orders.

## Rate Limits

The client does not slow down or retry your calls. BingX says that going over the limit of a call
once blocks that call for 5 minutes, and that repeating a request that fails can block it too. See
[BingX's rate limits](https://developers.bingx.com/api-docs/en?view=docs&id=rate-limit).

## Skipping Validation

If a response raises `ValidationError` because BingX changed it, pass `validate=False` to that
call, or to `BingX.new()`. You then get the reply as BingX sent it: numbers sent as text stay text,
and timestamps are not `datetime`. The `cancelResult` and `replaceResult` of `client.swap.trade` become
the texts `'true'` and `'false'`, and Python takes both as true.

**Do not repeat a call that places an order or moves funds just to skip validation.** The first one may
have worked: see [When an Order May Have Been Placed](#when-an-order-may-have-been-placed).
