# Error Handling

Every exception below derives from `typed_edgex.Error` and is importable from the package root.

| Exception | Raised when |
| --- | --- |
| `AuthError` | HTTP `401`/`403`, a rejected signature, missing or malformed credentials, or a call that needs a key the client does not have |
| `RateLimited` | HTTP `429`, or the code `RATE_LIMIT_EXCEEDED` or `CREATE_ORDER_RATE_LIMIT_EXCEED` |
| `BadRequest` | any other error code of edgeX, such as `INSUFFICIENT_BALANCE`, and requests refused before sending: a price on a market order, or a size with too many decimals |
| `ApiError` | HTTP `5xx` or `408`, an error without edgeX's own code, such as a proxy's page, or edgeX described a withdrawal differently from your request, in which case nothing is sent |
| `NetworkError` | no response: the connection failed, timed out or dropped |
| `ValidationError` | the response did not match its declared type |

`AuthError`, `RateLimited` and `BadRequest` are kinds of `ApiError`, so catch `ApiError` last.
edgeX's own error code is on `.code`.

```python
from typed_edgex import (
  ApiError,
  AuthError,
  BadRequest,
  EdgeX,
  NetworkError,
  RateLimited,
)

async with EdgeX.new() as client:
  try:
    account = await client.account.info()
  except AuthError as e:
    print('check the credentials:', e)
  except RateLimited:
    print('slow down')
  except BadRequest as e:
    print('rejected:', e.code)
  except ApiError as e:
    print('edgeX failed:', e)
  except NetworkError as e:
    print('no answer:', e)
```

## After A Lost Reply

Nothing is retried for you. A read can simply be sent again. A write may have gone through, so
find out before you repeat it. A plain `ApiError` or a `ValidationError` on a write is just as
uncertain.

| Call | Your id | How to find out |
| --- | --- | --- |
| `order.create` | `clientOrderId` | [`order.get_by_client_id`](../how-to/place-and-manage-orders.md#if-the-reply-is-lost) |
| `order.amend`, `order.chase` | `clientRequestId` | [`order.amendments`](../how-to/place-and-manage-orders.md#amend) |
| `transfer.create` | `client_transfer_id` | [recent outgoing transfers](../how-to/transfer-and-withdraw.md#if-the-reply-is-lost) |
| `asset.submit` | `clientWithdrawId` | [recent withdrawals](../how-to/transfer-and-withdraw.md#if-the-withdrawals-reply-is-lost), by time and amount |

If you leave out an order, request or transfer id, a random one is sent and not reported back, so
there is nothing to look up.

`NetworkError.sent` is `False` when the request never reached edgeX.

## Failures That Do Not Raise

- **Cancels** answer successfully even when an order was not cancelled. Check each result in
  `cancelResultMap`.
- **Amendments** end as `AMENDMENT_FAILED` in `order.amendments`.
- **Transfers** can fail after being accepted: read `status` in `transfer.transfers_out`.
- **Unknown ids** in a read by id, or in the ticker, return an empty list.

## Streams

A dropped connection raises `NetworkError` from the stream, and nothing resubscribes: see
[When The Connection Drops](../how-to/listen-to-live-streams.md#when-the-connection-drops). An
unknown channel raises `BadRequest`.

## Validation

Responses are validated by default. A `ValidationError` means edgeX answered with something the
types do not describe. After a write, that means the request did arrive: look up what happened
instead of sending it again. Pass `validate=False` to one call, or to `EdgeX.new(...)`, to get
the raw data instead.
