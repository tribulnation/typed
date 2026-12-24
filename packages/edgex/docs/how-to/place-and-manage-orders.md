# Place & Manage Orders

Placing and amending orders needs the [signer key](../authenticated-setup.md): the client signs
each order for you. Reading and cancelling need only the API key, secret and passphrase.

Contracts are named by id (see [Look Up A Contract](fetch-market-data.md#look-up-a-contract)).
Prices must be multiples of the contract's `tickSize`, and sizes of its `stepSize`.

## Place A Limit Order

```python
from decimal import Decimal
from uuid import uuid4
from typed_edgex import EdgeX

async with EdgeX.new() as client:
  placed = await client.order.create(
    {
      'type': 'LIMIT',
      'contractId': '30000001',
      'side': 'BUY',
      'size': Decimal('0.001'),
      'price': Decimal('40000'),
      'timeInForce': 'POST_ONLY',
      'clientOrderId': str(uuid4()),
    }
  )
  print(placed['orderId'])
```

`timeInForce` is `GOOD_TIL_CANCEL`, `POST_ONLY`, `IMMEDIATE_OR_CANCEL` or `FILL_OR_KILL`. An
order expires after 22 days unless you set `expireTime`.

## If The Reply Is Lost

Nothing is retried for you. After a `NetworkError` or a plain `ApiError`,
the order may or may not have been placed. Look it up by the `clientOrderId` you passed:

```python
from decimal import Decimal
from uuid import uuid4
from typed_edgex import (
  ApiError,
  AuthError,
  BadRequest,
  EdgeX,
  NetworkError,
  RateLimited,
  ValidationError,
)
from typed_edgex.order.create import LimitOrderRequest

async with EdgeX.new() as client:
  client_order_id = str(uuid4())
  order: LimitOrderRequest = {
    'type': 'LIMIT',
    'contractId': '30000001',
    'side': 'BUY',
    'size': Decimal('0.001'),
    'price': Decimal('40000'),
    'timeInForce': 'GOOD_TIL_CANCEL',
    'clientOrderId': client_order_id,
  }
  try:
    await client.order.create(order)
  except (AuthError, BadRequest, RateLimited):
    raise  # refused: it was not placed
  except (ApiError, NetworkError, ValidationError):
    found = await client.order.get_by_client_id([client_order_id])
    print(found[0]['status'] if found else 'not found')
```

Only if it is not there, send it again with the same `clientOrderId`: edgeX's docs say that id
prevents duplicates. In our test, repeating an order that was still open returned its id and
placed nothing new; we have not tested it for one that has closed. Set `expireTime` as well, or the repeat is a
different order: it counts from now when left out. An order placed without one gets a random id that you never see, so it cannot be looked up.

## Market Orders And Capping The Price

A market order does not protect you from a bad price. Its signature allows buying at up to ten
times the oracle price, and selling down to one tick. A `price` on a market order is refused
with `BadRequest`.

To cap the price, place a limit order with `IMMEDIATE_OR_CANCEL`. It fills at your price or
better, and whatever is left is cancelled:

```python
from decimal import Decimal
from uuid import uuid4
from typed_edgex import EdgeX

async with EdgeX.new() as client:
  await client.order.create(
    {
      'type': 'LIMIT',
      'contractId': '30000001',
      'side': 'BUY',
      'size': Decimal('0.001'),
      'price': Decimal('47000'),  # the most you will pay
      'timeInForce': 'IMMEDIATE_OR_CANCEL',
      'clientOrderId': str(uuid4()),
    }
  )
```

If you do want a market order, use `'type': 'MARKET'` and leave out `price` and `timeInForce`.

## Take-Profit And Stop-Loss

`openTp` and `openSl` are placed once the order opens a position. Their side is the opposite of
the order's:

```python
from decimal import Decimal
from uuid import uuid4
from typed_edgex import EdgeX

async with EdgeX.new() as client:
  await client.order.create(
    {
      'type': 'LIMIT',
      'contractId': '30000001',
      'side': 'BUY',
      'size': Decimal('0.001'),
      'price': Decimal('40000'),
      'timeInForce': 'GOOD_TIL_CANCEL',
      'clientOrderId': str(uuid4()),
      'openTp': {
        'side': 'SELL',
        'size': Decimal('0.001'),
        'triggerPrice': Decimal('45000'),
        'triggerPriceType': 'LAST_PRICE',
        'price': Decimal('45000'),
        'clientOrderId': str(uuid4()),
      },
      'openSl': {
        'side': 'SELL',
        'size': Decimal('0.001'),
        'triggerPrice': Decimal('38000'),
        'triggerPriceType': 'LAST_PRICE',
        'price': Decimal('37900'),
        'clientOrderId': str(uuid4()),
      },
    }
  )
```

Without a `price`, a leg becomes a market order when it triggers, with the same wide limits as
above. For a stop or take-profit on its own, use the types `STOP_LIMIT`, `STOP_MARKET`,
`TAKE_PROFIT_LIMIT` and `TAKE_PROFIT_MARKET` with a `triggerPrice` and a `triggerPriceType`. Set
`reduceOnly` to `True`: without it, a stop that triggers after the position is closed opens a new
one.

These orders also expire after 22 days unless you set `expireTime` on each one.

## Check Orders

```python
from typed_edgex import EdgeX

async with EdgeX.new() as client:
  page = await client.order.active(filter_contract_id_list=['30000001'])
  for order in page['dataList']:
    print(order['id'], order['side'], order['price'], order['size'], order['status'])
  orders = await client.order.get(['564829588270612618'])
```

To follow them live, use the
[account stream](listen-to-live-streams.md#account-updates).

## Amend

Amending changes an open order in place. For a limit order, send both price and size, even if
only one changes. `size` is the new total, counting what has already filled. An API key
created before edgeX supported amendments is refused with an unauthorized signer error: delete it
and create a new one.

```python
from decimal import Decimal
from uuid import uuid4
from typed_edgex import EdgeX

async with EdgeX.new() as client:
  request_id = str(uuid4())
  amendment = await client.order.amend(
    {
      'orderId': '564829588270612618',
      'price': Decimal('40100'),
      'size': Decimal('0.002'),
      'clientRequestId': request_id,
    }
  )
  if amendment['status'] == 'AMENDMENT_ACCEPTED':  # still pending
    [amendment] = await client.order.amendments([request_id])
  print(amendment['status'], amendment['failureReason'])
```

It can stay `AMENDMENT_ACCEPTED` for a moment, and end as `AMENDMENT_SUCCEEDED` or
`AMENDMENT_FAILED`. A failed amendment does not raise.

## Cancel

A cancel reports failures inside a successful answer, so one that failed does not raise. Check
each order's result:

```python
from typed_edgex import EdgeX

async with EdgeX.new() as client:
  result = await client.order.cancel(['564829588270612618'])
  for order_id, outcome in result['cancelResultMap'].items():
    if outcome != 'SUCCESS':
      print(order_id, 'was not cancelled:', outcome)

  await client.order.cancel_by_client_id(['my-order-1'])
  await client.order.cancel_all(filter_contract_id_list=['30000001'])
```

`cancel_all()` without filters cancels every active order, take-profits and stop-losses
included.
