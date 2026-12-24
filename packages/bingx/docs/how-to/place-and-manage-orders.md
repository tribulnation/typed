# Place & Manage Orders

Orders need an API key with permission to trade. See [API Keys Setup](../api-keys.md).

The examples use `demo=True`, which trades USDT-M perpetuals with virtual money.
**Without it, the same code places real orders.**

## Place, Query And Cancel

This order is 5% under the market, so it stays open until it is cancelled:

```python
from decimal import Decimal
from uuid import uuid4

from typed_bingx import BingX

async with BingX.new(demo=True) as client:
  mode = await client.swap.trade.position_mode()
  best = (await client.swap.market.book_ticker('BTC-USDT'))['book_ticker']

  placed = await client.swap.trade.place_order(
    {
      'symbol': 'BTC-USDT',
      'type': 'LIMIT',
      'side': 'BUY',
      'positionSide': 'LONG' if mode['dualSidePosition'] else 'BOTH',
      'quantity': Decimal('0.001'),
      'price': (best['bid_price'] * Decimal('0.95')).quantize(Decimal('1')),
      'clientOrderId': uuid4().hex,
    }
  )
  order_id = placed['order']['orderId']

  found = await client.swap.trade.order_detail(symbol='BTC-USDT', order_id=order_id)
  print(found['order']['status'], found['order']['executedQty'])

  await client.swap.trade.cancel_order(symbol='BTC-USDT', order_id=order_id)
```

- An order is a typed dict. Its `type` decides which fields it needs, so a `LIMIT` order without
  a `price` fails type-checking. If you send it anyway, the client raises `BadRequest` and nothing
  reaches BingX.
- `positionSide` is `BOTH` in one-way mode. In hedge mode it is the position to change, `LONG` or
  `SHORT`.
- `quantity` is in the coin. BingX cuts the decimals that the contract does not allow.
- Set your own `clientOrderId`, and never repeat one. If a call fails halfway, it is how you find
  out whether the order exists. BingX converts it to lowercase. Only `LIMIT` and `MARKET` orders
  have one.

`client.swap.trade.test_order` checks an order without placing it. BingX checks less there, so
an order that passes can still be rejected.

## When A Call Fails

**An error does not always mean that no order was placed.** Read
[When an Order May Have Been Placed](../reference/error-handling.md#when-an-order-may-have-been-placed)
before you retry an order.

## Several Orders At Once

`batch_orders` places up to 5 orders:

```python
from decimal import Decimal
from uuid import uuid4

from typed_bingx import BingX

async with BingX.new(demo=True) as client:
  mode = await client.swap.trade.position_mode()
  position_side = 'LONG' if mode['dualSidePosition'] else 'BOTH'
  best = (await client.swap.market.book_ticker('BTC-USDT'))['book_ticker']
  price = (best['bid_price'] * Decimal('0.95')).quantize(Decimal('1'))

  result = await client.swap.trade.batch_orders(
    [
      {
        'symbol': 'BTC-USDT',
        'type': 'LIMIT',
        'side': 'BUY',
        'positionSide': position_side,
        'quantity': Decimal('0.001'),
        'price': price - offset,
        'clientOrderId': uuid4().hex,
      }
      for offset in (0, 100)
    ]
  )
  for order in result['orders']:
    print(order['orderId'], order['status'])
```

If only some orders fail, the call raises an error **and the others are live**. See
[Batches That Partly Fail](../reference/error-handling.md#batches-that-partly-fail).

## Open Orders And Cancel All

```python
from typed_bingx import BingX

async with BingX.new(demo=True) as client:
  open_orders = await client.swap.trade.open_orders('BTC-USDT')
  print(len(open_orders['orders']))

  result = await client.swap.trade.cancel_all_orders('BTC-USDT')
  for order in result['failed'] or []:
    print('Not cancelled:', order['orderId'], order['errorMessage'])
```

- `cancel_all_orders` without a symbol cancels the orders of every contract.
- It succeeds even if some orders were not cancelled, so check `failed`.
- `cancel_all_after` cancels all your open orders unless you call it again in time. Check that its
  `status` is `ACTIVATED`, and do not count on it after an error. Demo trading does not have it.

**Do not use `status` to tell if a partly filled order is still open.** After you cancel the rest of it,
`order_detail` and `all_orders` keep saying `PARTIALLYFILLED`. It is open only if `open_orders` has it.
On `client.swap.streams.private.orders` the cancellation arrives as `CANCELED`.

**Do not use `order_detail` to tell if an order is post-only.** Its `postOnly` is false for a post-only
order too. `open_orders` says true.

## Change An Order

- `client.swap.trade.amend_order` changes the size of an open `LIMIT` order. It can only make it
  smaller.
- `client.swap.trade.cancel_replace` cancels an order and places another. The two steps can fail
  apart, so you can end up with no order, or with both: check `cancelResult` and `replaceResult`.
- `cancelRestriction` only cancels an order in the status you give. A resting limit order is `PENDING`,
  so use `ONLY_PENDING` for it: `ONLY_NEW` does not match.

## Spot And Coin-M

`client.spot.trade` and `client.cswap.trade` have `place_order`, `order_detail`, `open_orders`,
`cancel_order` and `cancel_all_orders` too. They have no demo trading, so **every order there is
real**. They follow BingX's documentation, and no order has been placed with them to check it.

| | USDT-M perpetuals | Spot | Coin-M perpetuals |
|---|---|---|---|
| Symbol | `BTC-USDT` | `BTC-USDT` | `BTC-USD` |
| `quantity` | In the coin | In the coin | In contracts |
| Your own identifier | `clientOrderId` | `newClientOrderId` | `clientOrderId` |
| `positionSide` | Yes | No | Yes |
| Batches | `batch_orders` | `batch_orders` | None |

- To buy at the market price on spot, BingX asks for `quoteOrderQty`, the amount to spend, instead of
  `quantity`.
- On Coin-M, trigger and trailing orders have their own method, `client.cswap.trade.place_trigger_order`.
- On spot, your own identifier only finds orders of the last 2 hours.
- Also here, `cancel_all_orders` without a symbol cancels the orders of every symbol.
