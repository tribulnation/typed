# Error Handling

All exceptions can be imported from `typed_gate`, and inherit from `Error`:

| Exception | Meaning |
|---|---|
| `ApiError` | Gate answered with an error. The next three are kinds of `ApiError` |
| `AuthError` | A credential is missing or was rejected, or the key lacks a permission or IP address |
| `BadRequest` | The request is malformed, has a wrong value, or names something that does not exist |
| `RateLimited` | Too many requests |
| `NetworkError` | No answer, or the connection dropped |
| `ValidationError` | Gate answered with something that does not match the documented type |
| `LogicError` | The testnet does not have that product, or a `_paged` walk cannot continue without skipping rows |

```python
from typed_gate import ApiError, AuthError, Gate, NetworkError, RateLimited

async with Gate.new() as client:
  try:
    print(await client.spot.accounts())
  except AuthError as error:
    print('check the API key', error.code)
  except RateLimited:
    print('slow down')
  except ApiError as error:
    print('error from Gate', error.code, error)
  except NetworkError:
    print('no answer')
```

Catch `AuthError`, `BadRequest` and `RateLimited` before `ApiError`.

## Error Codes

`error.code` is Gate's own label, such as `BALANCE_NOT_ENOUGH`, or its number where it sends no label. It is `None` if the error does not prove that Gate refused the request. Gate lists them in [its documentation](https://www.gate.com/docs/developers/apiv4/en/#error-handling).

A request with a misspelled field or a wrong value raises `BadRequest` with "not sent" in the message, and no code: nothing left your machine.

## Was My Order Placed?

Some errors do not tell. The order, or any other request that changes something, may have gone through after:

- `NetworkError`: the answer was lost. If `error.sent` is `False`, the request never left and it is safe to repeat it
- An `ApiError` whose `code` is `None`: Gate itself failed or timed out, or something in between answered. The message says what it was
- An `ApiError` whose message says that the order already exists, such as `ORDER_EXISTS`: an earlier attempt went through. Its `code` is `None` too
- An `ApiError` from `client.bot` whose result is still pending. Its last argument is what Gate knows so far, such as the `strategy_id`: look for that bot before creating another
- `ValidationError`: Gate did answer, but the client could not read it

Send your own `text` with each order, and look for it before trying again:

```python
from typed_gate import Error, Gate

async with Gate.new() as client:
  try:
    await client.futures.create_order(
      {
        'contract': 'BTC_USDT',
        'size': '1',
        'price': '40000',  # use one near the market: Gate refuses others
        'tif': 'poc',
        'text': 't-myorder2',
      },
      settle='usdt',
    )
  except Error:
    print(await client.futures.order(order_id='t-myorder2', settle='usdt'))
```

If Gate does not find it, that is not proof. Spot orders that already ended, such as market orders, cannot be found by `text`, nor can futures orders canceled more than a minute ago without a fill. Look for your `text` in `orders` with `status='finished'` too.
