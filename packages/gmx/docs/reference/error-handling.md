# Error Handling

Every surface raises the same exceptions, importable from `typed_gmx`:

| Exception | Raised when |
| - | - |
| `NetworkError` | No reply: no connection, a timeout, or a dropped stream |
| `ValidationError` | A reply or frame did not match its expected shape |
| `ApiError` | GMX or your node failed, or something in front of them answered. The request may have been executed (base class of the three below) |
| `BadRequest` | GMX refused the request, or it did not fit its type and was not sent |
| `AuthError` | HTTP 401 or 403, or a missing or invalid wallet |
| `RateLimited` | HTTP 429, or a full stream connection |
| `LogicError` | The client was used incorrectly, or the chain does not have what was asked for |

All of them derive from `Error`.

## Recommended Pattern

```python
from typed_gmx import ApiError, BadRequest, GMX, NetworkError, RateLimited, ValidationError

async with GMX.new(public=True) as client:
  try:
    tickers = await client.api.markets.tickers()
  except RateLimited as e:
    delay = e.args[-1]  # the `Retry-After` header, as text, or None
  except BadRequest as e:
    print('refused:', e.code, e.args[0])
  except ApiError as e:
    reply = e.args[1]
    print('failed:', reply['status'], reply.get('traceId'))
  except (NetworkError, ValidationError):
    ...
```

## GMX API and Oracle API

An error carries a sentence, then the whole reply with its HTTP `status` and, when there is one, the
`traceId` that GMX asks for in a support request. `code` is GMX's own error code, or `None`.

| Reply | Exception |
| - | - |
| 401, 403 | `AuthError` |
| 429 | `RateLimited`, with the `Retry-After` header as its last argument |
| Any other 4XX but 408, with GMX's own error | `BadRequest` |
| 408, 5XX, or a page that is not GMX's | `ApiError` |

Some codes that GMX documents for orders:

| `code` | Meaning |
| - | - |
| `ORDER_CHANGE_PENDING` | The order already waits for an edit or a cancel |
| `ORDER_CHANGE_MIXED_BATCH` | One request for a delayed cancel and for a cancel of a market order |
| `SUBACCOUNT_APPROVAL_INVALID` | The subaccount's approval is not on chain yet, or does not fit |

An order can also fail with a normal reply: `submit` and `status` then have `status` and `error`,
and nothing is raised.

**Closing in an unbalanced pool.** The price impact of a close can exceed the position. `prepare` then
fails with a 500, and a close that you send anyway is cancelled.

## After `submit`

On the first submission, `BadRequest`, `AuthError` and `RateLimited` mean that the order was refused.
**Every other error leaves it possibly live**, `ValidationError` included. Follow
[When the Outcome Is Unknown](../how-to/place-orders.md#when-the-outcome-is-unknown), and never sign
a new order again before its deadline has passed. Even then, check first whether it executed. A
withdrawal has [its own check](../how-to/deposit-and-withdraw.md#when-the-outcome-is-unknown).

## Indexer

A query that the indexer does not accept raises `BadRequest`, such as one with an unknown column.
Any other failure raises `ApiError`. The second argument is the list of GraphQL errors.

## Contracts

| Problem | Exception |
| - | - |
| No `rpc_url`, or a contract that the chain does not have | `LogicError` |
| A value that does not fit its Solidity type | `BadRequest`, not sent |
| The contract refuses the call | `ApiError`, with the name of the contract's error as `code` |
| The node fails | `ApiError`, `RateLimited` or `AuthError` |

```python
from typed_gmx import ApiError, GMX

async with GMX.new(public=True, rpc_url='https://arb1.arbitrum.io/rpc') as client:
  try:
    await client.contracts.reader.get_markets(start=100_000, end=100_001)
  except ApiError as e:
    print(e.code)  # 'Panic': the start is past the end
```

## Transactions

`client.transactions` raises the same exceptions for your node. `sign` sends nothing:

| Problem | Exception from `sign` |
| - | - |
| The transaction is neither to one of GMX's routers on this chain nor an approval of its `Router` | `LogicError` |
| No `rpc_url` | `LogicError` |
| A client without a wallet | `AuthError` |
| The transaction would fail | `ApiError`, with the name of the contract's error as `code`, such as `InsufficientExecutionFee` |
| The wallet cannot pay for it | `ApiError`, with the node's own message |

MegaETH's public node does not say why a transaction would fail: `code` is then `3`.

After `send_signed`, keep the signed transaction until you know what became of it:

| Exception from `send_signed` | Meaning |
| - | - |
| `NetworkError` with `sent=False` | This call sent nothing |
| Any other `NetworkError` | The outcome is unknown: it may be mined |
| `ApiError` | The node answered with an error and does not show the transaction. Usually a refusal, but not after an earlier send of the same one, or when the message is `already known` |

In every case the same signed transaction can be sent again: it cannot execute twice. **A newly
signed one can**, unless it has the same `nonce`.

`receipt` returns `None` until the transaction is mined. It raises nothing for one that reverted:
its `status` is then `'0x0'`.

## Streams

| Problem | Exception |
| - | - |
| The chain has no stream | `LogicError` |
| GMX does not serve the channel | `BadRequest` |
| The connection holds as many channels as GMX allows | `RateLimited` |
| The connection dropped, also after its 12 to 18 minutes | `NetworkError`, from every open stream |
| The channel is already open in this client | `RuntimeError` |

## Raised Before Any Request

- A wrong, missing or misspelled field, at any depth, raises `BadRequest`. So a misspelled stop
  loss is not silently lost.
- An empty key, as in `orders.get('')`, raises `BadRequest`.
- `sign` raises `BadRequest` for an empty batch or a value that does not fit its type, and
  `LogicError` for a delayed change on MegaETH. It does not check your numbers against the market.
- `GMX.new()` raises `AuthError` without a valid wallet unless `public=True`, and `ValueError` for
  an unknown `chain`.

## Timeouts

`GMX.new(timeout=65.0, ws_timeout=10.0)` sets both, in seconds. `timeout` bounds every HTTP request.
`submit` waits for the relay, and GMX itself gives up after 60 seconds:
with a shorter `timeout`, an order that GMX answers can end as a `NetworkError`. `ws_timeout` bounds the
WebSocket handshake and each subscription. Either one running out raises `NetworkError`.

## Operational Guidance

- The client never retries, and never switches to another host.
- Retry reads after `RateLimited`, `ApiError` and `NetworkError`, with backoff.
- Do not retry `BadRequest`, `AuthError` or `LogicError`: the answer will not change.
- A `ValidationError` usually means that GMX changed a reply. Pass `validate=False` to one call, or
  to `GMX.new()`, to receive the data unchecked meanwhile. It then comes as GMX sends it, with
  amounts and times as text or numbers.
