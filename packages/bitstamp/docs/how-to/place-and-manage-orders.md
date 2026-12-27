# Place & Manage Orders

Needs credentials with trading permission, see [API Keys Setup](../api-keys.md). These
examples trade with real funds.

On a real account, these have been run, on spot markets: `buy_limit` with `moc_order` and with
`ioc_order`, `sell_limit` with `ioc_order`, `cancel_order` by `id`, `order_status`, and
`open_orders` and `market_open_orders` with no order open. The other calls and flags on this page
have not, and neither has any order on a perpetual.

## Place An Order

```python
from uuid import uuid4
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  order = await client.orders.buy_limit(
    market_symbol='btcusd',
    price='20000',
    amount='0.001',
    client_order_id=str(uuid4()),
    moc_order=True,
  )
  print(order['id'], order['datetime'])
```

`amount` is in base currency, BTC here. Give prices and amounts as text or `Decimal`.

**Always send a `client_order_id`**, and save it first. It is how you find the order if the
reply is lost. Make it unique: Bitstamp does not promise to reject a repeated one.

Optional flags of a limit order:

- `moc_order`: post only.
- `ioc_order`: cancel what does not execute at once.
- `fok_order`: execute all of it at once, or cancel it.
- `gtd_order`: cancel it at `expire_time`, or at 00:00 UTC if that comes first.

| Method | Order |
|---|---|
| `buy_limit`, `sell_limit` | At your price or better |
| `buy_market`, `sell_market` | At market price, for an amount of base currency |
| `buy_instant` | At market price, for an amount of counter currency to spend |
| `sell_instant` | At market price, for an amount of base currency, or of counter currency with `amount_in_counter=True` |

## After An Uncertain Error

`BadRequest`, `AuthError` and `RateLimited` mean that the order was rejected. After a
`NetworkError`, a `ValidationError` or any other `ApiError`, **the order may exist**. Look it
up before you send it again.

```python
from uuid import uuid4
from typed_bitstamp import Bitstamp
from typed_bitstamp.core.exc import (
  ApiError,
  AuthError,
  BadRequest,
  NetworkError,
  RateLimited,
  ValidationError,
)

async with Bitstamp.new() as client:
  client_order_id = str(uuid4())
  print('Placing', client_order_id)  # Keep it, to look the order up later.
  try:
    order = await client.orders.buy_limit(
      market_symbol='btcusd',
      price='20000',
      amount='0.001',
      client_order_id=client_order_id,
    )
    print('Placed', order['id'])
  except (BadRequest, AuthError, RateLimited):
    raise  # Rejected: there is no order.
  except (NetworkError, ValidationError, ApiError):
    state = await client.orders.order_status({'client_order_id': client_order_id})
    print('It exists', state['id'], state['status'])
```

`order_status` can fail too, and that does not prove that there is no order:

- If Bitstamp does not find the order, it raises `BadRequest` with code `404.002`. Wait a few
  seconds and ask again: the order may still be on its way.
- After any other error, you still do not know. Ask again. If the lookup keeps failing, check
  `open_orders` and your transactions.

An `ApiError` with code `500.016` means that Bitstamp timed out. Its body, in
`error.args[1]`, has the `order_id` to look up.

## Look Up An Order

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  state = await client.orders.order_status({'id': '1234567890123456'})
  print(state['status'], state['amount_remaining'])
  for trade in state.get('transactions', []):
    print(trade['price'], trade['fee'])
```

Pass one dict, with `id` or `client_order_id`. `status` is `Open`, `Finished`, `Expired` or
`Canceled`. Closed orders are available for 30 days. `datetime` is when the order was placed or, once
it is no longer open, when it ended.

An immediate-or-cancel order that finds no match ends as `Canceled`, with the whole amount in
`amount_remaining`.

`fee` was in the counter currency in every trade we have seen, for a buy and for a sale of BTC/USD
and for a sale of USDC/USD. Nothing says whether a trade was maker or taker.

## List Open Orders

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  for order in await client.orders.open_orders():
    print(order['id'], order['market'], order.get('price'), order['amount'])
```

`market_open_orders('btcusd')` lists one market. Both replies can be 10 seconds old, so use
`order_status` for the current state of an order.

## Cancel An Order

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  canceled = await client.orders.cancel_order({'id': '1234567890123456'})
  print(canceled['status'])
```

It also takes `{'client_order_id': ...}`. If `status` is `Cancel pending`, the order is not
canceled yet: check it with `order_status`. An order that is no longer open raises an error.
After an uncertain error, check it with `order_status` too.

## Cancel Several Orders

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  result = await client.orders.cancel_market_orders('btcusd')
  print(result['success'], len(result['canceled']))
```

`cancel_all_orders()` covers every market. If `success` is `False`, some orders are still open.

## Replace An Order

```python
from uuid import uuid4
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  replaced = await client.orders.replace_order({
    'id': '1234567890123456',
    'price': '21000',
    'amount': '0.001',
    'client_order_id': str(uuid4()),
  })
  print(replaced['orig_order_id'], replaced['order_id'])
```

The new order has its own ID. After an uncertain error, it may exist: look up both orders with
`order_status` before you try again.

## Trade Perpetuals

The same methods work on perpetuals, which also need `margin_mode` and `leverage`. You can
estimate the effect of an order first, without placing it:

```python
from decimal import Decimal
from uuid import uuid4
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  impact = await client.derivatives.estimated_order_impact(
    'BTC/USD-PERP',
    order_side='BUY',
    order_type='LIMIT',
    price=Decimal('20000'),
    amount=Decimal('0.001'),
    margin_mode='ISOLATED',
    leverage=Decimal('2'),
  )
  print(impact['is_order_placeable'], impact['estimated_fee'])

  order = await client.orders.buy_limit(
    market_symbol='btcusd-perp',
    price='20000',
    amount='0.001',
    margin_mode='ISOLATED',
    leverage='2',
    client_order_id=str(uuid4()),
  )
  print(order['id'])
```

`reduce_only=True` makes an order only reduce your position. For a stop loss, a take profit or
a trailing order, set `subtype`.

## Close A Position

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  for position in await client.derivatives.market_open_positions('btcusd-perp'):
    closed = await client.derivatives.close_position(position['id'])
    print(closed['id'], closed['status'])
```

This example closes every position in the market, at market price. After an uncertain error,
check `position_status` before you try again.
