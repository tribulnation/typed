# Place & Manage Orders

Trading methods are available both over REST (`spot.trading`) and over the authenticated
WebSocket connection (`trading_ws`) -- a plain request/reply call, `await`ed directly
like an HTTP call, not a subscription. Both need credentials -- see
[API Keys Setup](../api-keys.md).

## Place An Order (REST)

```python
from typed_kraken import Kraken

async with Kraken.new() as client:
  order = await client.spot.trading.add_order({
    'pair': 'XBTUSD',
    'type': 'buy',
    'ordertype': 'limit',
    'volume': '0.0001',
    'price': '10000',
    'validate': True,
  })
  print(order)
```

`add_order` takes a single `order` argument -- a dict shaped by `ordertype` (a market
order needs no `price`, a limit order does, and so on for every other order type), so
the required fields you get autocomplete for change with it.

The `validate` *inside* the order dict is Kraken's own dry-run flag: set `True` and the
order is checked but never reaches the matching engine, so no `txid` comes back. It's
unrelated to `add_order`'s own `validate=` keyword argument, which controls whether the
*response* is validated against its schema -- pass that one directly to the call, not
inside the dict.

## Place An Order (WebSocket)

```python
from typed_kraken import Kraken

async with Kraken.new() as client:
  result = await client.trading_ws.add_order({
    'symbol': 'XBT/USD',
    'side': 'buy',
    'order_type': 'limit',
    'order_qty': 0.0001,
    'limit_price': 10000.0,
    'validate': True,
  })
  print(result)
```

Field names differ from REST (`order_qty` vs `volume`, `limit_price` vs `price`,
`symbol` vs `pair`) -- Spot and the WebSocket API are distinct protocols, not one
surface reachable two ways. The dry-run `validate` field inside the dict, versus the
method's own `validate=` keyword argument, works the same way as REST above.

## List & Query Orders

```python
from typed_kraken import Kraken

async with Kraken.new() as client:
  open_orders = await client.spot.account.open_orders()
  closed_orders = await client.spot.account.closed_orders()
  one = await client.spot.account.query_orders(txid='O-ABC12-34567')
```

`open_orders`/`closed_orders` return every matching order; `query_orders` looks up a
specific `txid` (or comma-joined list of up to 50). `closed_orders` returns 50 results
at a time, most recent first -- page further back with its `ofs`/`start`/`end`
parameters.

## Amend, Cancel, Cancel All

```python
from typed_kraken import Kraken

async with Kraken.new() as client:
  await client.spot.trading.amend_order(txid='O-ABC12-34567', order_qty='0.0002')
  await client.spot.trading.cancel_order(txid='O-ABC12-34567')
  await client.spot.trading.cancel_all()
```

`amend_order` edits a live order in place, preserving its `txid` and queue priority
where possible. Kraken retires the older `edit_order` on 1 February 2027. The WebSocket
equivalents (`trading_ws.amend_order`, `.cancel_order`) take the same
identifiers -- `order_id`/`cl_ord_id`/`order_userref` -- and also accept lists to cancel
several orders in one call.

## Batch Orders

```python
from typed_kraken import Kraken

async with Kraken.new() as client:
  await client.spot.trading.add_order_batch(
    pair='XBTUSD',
    orders=[{'ordertype': 'limit', 'type': 'buy', 'volume': '0.0001', 'price': '10000'}],
    validate=True,
  )
  await client.spot.trading.cancel_order_batch(orders=['O-ABC12-34567'])
```

`trading_ws.batch_add`/`.batch_cancel` do the same over WebSocket, up to 15 orders
per batch.

## Order Groups

`add_group` places related orders in one call, and Kraken manages them from there:

| `group_type` | What it does |
|---|---|
| `oco` | Two orders at once. As one fills, the other is reduced or cancelled. |
| `oto` | An entry order that creates one more order as it fills. |
| `bracket` | An entry order that creates a take-profit and a stop-loss exit as it fills. |

```python
from decimal import Decimal
from typed_kraken import Kraken

async with Kraken.new() as client:
  placed = await client.spot.trading.add_group({
    'group_type': 'bracket',
    'primary_order': {
      'ordertype': 'limit', 'type': 'buy', 'pair': 'XBTUSD',
      'volume': Decimal('0.0001'), 'price': Decimal(50000),
    },
    'orders': [
      {
        'ordertype': 'take-profit', 'type': 'sell', 'pair': 'XBTUSD',
        'volume': Decimal('0.0001'), 'price': Decimal(55000),
      },
      {
        'ordertype': 'stop-loss', 'type': 'sell', 'pair': 'XBTUSD',
        'volume': Decimal('0.0001'), 'price': Decimal(48500),
      },
    ],
  })
  await client.spot.trading.cancel_group(group_id=placed['group_id'])
```

Every order of a group has the same pair and quantity. If Kraken refuses one, it places none.
Open orders, closed orders and `streams.private.executions` report the `group_id`,
`group_type` and `group_role` of each order.

`trading_ws.add_group` and `.cancel_group` do the same over WebSocket.

Groups replace the conditional close of a single order (`close`, or `conditional` over
WebSocket), which Kraken retires on 1 February 2027. The order becomes the `primary_order` of an
`oto` group, and its close order the only entry of `orders`.

## Dead Man's Switch

```python
from typed_kraken import Kraken

async with Kraken.new() as client:
  await client.spot.trading.cancel_all_orders_after(timeout=60)
```

Starts (or resets) a countdown that cancels every one of your orders if it's not reset
before it expires -- protects resting orders against a client-side network failure.
Call again with `timeout=0` to disable it. `trading_ws.cancel_all_orders_after`
does the same over the WebSocket connection.

## Identifying Orders

Every order accepts either Kraken's own `txid`/`order_id`, or a client-supplied
`cl_ord_id`/`order_userref` set at creation time, for later amend/cancel/query calls.
`userref`/`order_userref` is not required to be unique, so it also works as a group tag --
`cancel_order(txid=<userref>)` cancels every order sharing it.
