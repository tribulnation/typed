# Error Handling

All exceptions can be imported from `typed_okx`, and inherit from `Error`:

| Exception | Meaning |
|---|---|
| `ApiError` | OKX answered with an error. The next three are kinds of `ApiError` |
| `AuthError` | A credential is missing or was rejected, or the key lacks a permission, IP address or fee tier |
| `BadRequest` | The request is malformed, has a wrong value, or names something that does not exist |
| `RateLimited` | Too many requests, or OKX is too busy |
| `NetworkError` | No answer, or the connection dropped |
| `ValidationError` | OKX answered with something that does not match the documented type |
| `LogicError` | A `_paged` walk cannot continue without skipping rows |

```python
from typed_okx import OKX, ApiError, AuthError, NetworkError, RateLimited

async with OKX.new() as client:
  try:
    print(await client.account.balance())
  except AuthError as error:
    print('check the API key and the site', error.code)
  except RateLimited:
    print('slow down')
  except ApiError as error:
    print('error from OKX', error.code, error)
  except NetworkError:
    print('no answer')
```

Catch `AuthError`, `BadRequest` and `RateLimited` before `ApiError`.

## Error Codes

`error.code` is OKX's own code, as a string, or `None` if the answer had none or nothing was sent. OKX explains them all in [its documentation](https://www.okx.com/docs-v5/en/#error-code). Some that are common:

| Code | Exception | Meaning |
|---|---|---|
| `50110` | `AuthError` | Your IP address is not in the key's list. It may be the IPv6 one |
| `50101` | `AuthError` | A demo key in production, or the opposite |
| `50119` | `AuthError` | The key does not exist. Check `site` too |
| `50011` | `RateLimited` | Too many requests |
| `51001` | `BadRequest` | The instrument does not exist |
| `51020` | `ApiError` | The order is below the minimum size |
| `50036`, `50037` | `ApiError` | The request arrived after its `exp_time` |
| `60034`, `64003` | `AuthError` | The binary interface, or the channel, needs a higher fee tier |

If OKX sends data with the error, it is the last item of `error.args`. For example, `trading_bot.grid.amend_basic_params` says there how much you can add to the bot.

## Was My Order Placed?

Some errors do not tell. The order, or any other request that changes something, may have gone through after:

- `NetworkError`: the answer was lost. If `error.sent` is `False`, the request never left and it is safe to repeat it
- `ApiError` with code `50004`, `51054`, `51149` or, for conversions, `52912`: OKX timed out
- `ApiError` with code `50001`, `50026`, `64007` over WebSocket, or `52910`, `52911` and `52923` for conversions: OKX failed
- `RateLimited` with code `50013`: OKX is too busy, and does not say whether it dropped the request
- `ApiError` with code `51412`, when canceling: OKX timed out, or the order was triggered already
- `ApiError` with code `51016`, `50071`, `51065` for `algoClOrdId`, `51068` for `attachAlgoClOrdId` or, for conversions, `52909` and `52925`: the identifier was used before. This request did nothing, but the first one may have gone through, which is common after sending an order again. Other identifiers have their own code
- `ApiError` with code `51784`, for flexible loans: the first request with that `clOrdId` is still running, and may go through
- An error whose `code` is `None`: the answer was not OKX's own, but a web page for example, so nothing says what happened to the request. The message has the HTTP status. Except a `BadRequest` that says "not sent", and an `AuthError` for missing credentials: the client raised them before sending anything
- `ValidationError`: OKX did answer, but the client could not read it

Send your own `clOrdId` with each order, and look for it before trying again:

```python
from typed_okx import OKX, ApiError, Error
from typed_okx.trade.schemas import OrderRequest

order: OrderRequest = {
  'instId': 'BTC-USDT',
  'tdMode': 'cash',
  'side': 'buy',
  'ordType': 'post_only',
  'px': '40000',
  'sz': '0.001',
  'clOrdId': 'myorder2',
}

async with OKX.new() as client:
  try:
    await client.trade.place_order(order)
  except Error as error:
    print('failed', error)
    try:
      print(await client.trade.order(inst_id='BTC-USDT', cl_ord_id='myorder2'))
    except ApiError as lookup:
      if lookup.code != '51603':  # the order does not exist
        raise
      print('not placed')
```

Only `51603` means that there is no such order: after any other error, look again. An order can also arrive late, after you looked. A deadline prevents it: see [Set A Deadline](../how-to/place-and-manage-orders.md#set-a-deadline).

## Batches

- **Some orders failed:** the call returns normally. Check the `sCode` of each result: `'0'` is success, and after any code of [the list above](#was-my-order-placed) the order may exist.
- **All failed:** the call raises, with the `sCode` of one of them as `error.code`. The exception includes every result. If any of them has a code of that list, that is the code you get.

The [orders guide](../how-to/place-and-manage-orders.md#batches-can-partly-fail) has an example.

## Streams

When a connection drops, its streams raise `NetworkError` and you have to subscribe again: see [Reconnect](../how-to/listen-to-live-streams.md#reconnect). A stream also raises `ApiError` if OKX ends it because the account has too many connections to that channel.

A message of the [binary interface](../how-to/use-the-binary-interface.md) that cannot be read ends its connection: its streams and pending calls raise `ValidationError`.

The client never retries by itself.
