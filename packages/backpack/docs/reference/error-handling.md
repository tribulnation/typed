# Error Handling

```python
from typed_backpack import ApiError, Backpack, BadRequest, NetworkError, RateLimited

async with Backpack.new() as client:
  try:
    await client.order.cancel({'orderId': '28', 'symbol': 'SOL_USDC'})
  except RateLimited:
    print('too many requests')
  except BadRequest as error:
    print('wrong request', error.code)
  except ApiError as error:
    print('error', error.code)
  except NetworkError:
    print('no answer')
```

| Exception | When |
| --- | --- |
| `BadRequest` | the request is wrong, or what it names does not exist |
| `AuthError` | the key is missing, wrong or not allowed |
| `RateLimited` | too many requests |
| `ApiError` | any other error from Backpack; the three above are kinds of it |
| `NetworkError` | the request got no answer, or a stream lost its connection |
| `ValidationError` | the answer does not match its type |

All of them derive from `Error`. `error.code` is Backpack's own code, such as `INSUFFICIENT_FUNDS`.

A field that the request does not have, such as `reduce_only` for `reduceOnly`, raises `BadRequest`
before anything is sent.

## Orders With An Unknown Outcome

The order may have been placed after:

- a `NetworkError` or a `ValidationError`;
- an `ApiError` whose code is `TIMEOUT` or `SERVER_ERROR`, or one that
  [Backpack does not document](https://docs.backpack.exchange/);
- an `ApiError` without a code, where `error.code` is `None`. A `BadRequest` without a code is
  different: the client raised it, and sent nothing.

Do not send the order again before you look for its `clientId`:

```python
from typed_backpack import Backpack, BadRequest

async with Backpack.new() as client:
  try:
    order = await client.order.get({'clientId': 1001, 'symbol': 'SOL_USDC'})
    print('open', order['id'])
  except BadRequest:
    ended = await client.order.history(symbol='SOL_USDC')
    print([order for order in ended if order.get('clientId') == 1001])
```
