# Place & Manage Orders

Orders are signed, so the client needs an account and a key. See
[Authenticated Setup](../authenticated-setup.md). Signed calls have been run on
testnet, and one small order cycle on mainnet, both with EVM accounts: start on testnet, or with
small orders.
`Pacifica.new()` uses mainnet and real funds; `Pacifica.new(network="testnet")` uses
testnet, with its own `PACIFICA_TESTNET_*` variables.

## Limit Orders

```python
from decimal import Decimal
from uuid import uuid4
from typed_pacifica import Pacifica

async with Pacifica.new() as client:
  order = await client.orders.create_limit({
    'symbol': 'BTC',
    'side': 'bid',
    'price': Decimal('40000'),
    'amount': Decimal('0.001'),
    'tif': 'GTC',
    'reduce_only': False,
    'client_order_id': str(uuid4()),
  })
  print(order['order_id'])
```

`side` is `bid` to buy and `ask` to sell. `price` must be a multiple of the market's `tick_size`,
and `amount` of its `lot_size`; both come from `client.markets.info()`.

| `tif` | Behavior |
| --- | --- |
| `GTC` | stays until filled or cancelled |
| `ALO` | post-only: rejected if it would fill at once |
| `TOB` | post-only: moved to the best price that does not fill at once |
| `IOC` | fills what it can at once and cancels the rest |

An `ALO` order that would fill at once, or an `IOC` order that finds no match, does not raise: you
still get an `order_id`, and the order ends as `rejected` or `cancelled`. Check it with
`client.orders.history_by_id(order_id)`.

Set your own `client_order_id`, a UUID, on every order. It is how you
[find an order](../reference/error-handling.md#orders-with-an-unknown-outcome) whose reply was lost.

## Market Orders

```python
from decimal import Decimal
from typed_pacifica import Pacifica

async with Pacifica.new() as client:
  await client.orders.create_market({
    'symbol': 'BTC',
    'side': 'ask',
    'amount': Decimal('0.001'),
    'slippage_percent': Decimal('0.5'),
    'reduce_only': True,
  })
```

`slippage_percent` is in percent: `0.5` means 0.5%. What cannot fill within it is cancelled.

## Take Profit, Stop Loss And Stop Orders

```python
from decimal import Decimal
from typed_pacifica import Pacifica

async with Pacifica.new() as client:
  await client.orders.create_position_tpsl({
    'symbol': 'BTC',
    'side': 'ask',  # closes a long
    'take_profit': {'stop_price': Decimal('60000'), 'trigger_price_type': 'mark_price'},
    'stop_loss': {'stop_price': Decimal('38000'), 'trigger_price_type': 'mark_price'},
  })
  await client.orders.create_stop(
    symbol='BTC',
    side='ask',
    reduce_only=True,
    stop_order={
      'stop_price': Decimal('38000'),
      'limit_price': Decimal('37900'),
      'amount': Decimal('0.001'),
      'trigger_price_type': 'mark_price',
    },
  )
```

Without `limit_price`, a market order is sent at the trigger. Limit and market orders also take
`take_profit` and `stop_loss`. Cancel any of these with `client.orders.cancel_stop`.

## Edit And Cancel

```python
from decimal import Decimal
from typed_pacifica import Pacifica

async with Pacifica.new() as client:
  edited = await client.orders.edit(
    {'symbol': 'BTC', 'order_id': 123456789, 'price': Decimal('40500')}
  )
  await client.orders.cancel({'symbol': 'BTC', 'order_id': edited['order_id']})
  await client.orders.cancel_all(
    {'all_symbols': False, 'symbol': 'BTC', 'exclude_reduce_only': False}
  )
```

An edit replaces the order with a post-only one that has a new `order_id`. Your
`client_order_id` stays the same, and both `edit` and `cancel` accept it instead of `order_id`.

`cancel_all` also cancels open TWAP orders in the markets it covers. `exclude_reduce_only: False`
also cancels reduce-only orders, such as those that close a position; set it to `True` to keep them.

## Batches

A batch runs 1 to 10 actions in order, with no other user's orders in between. Some can fail while
others succeed, so check every result:

```python
from decimal import Decimal
from typed_pacifica import Pacifica

async with Pacifica.new() as client:
  batch = await client.orders.batch([
    {'type': 'Cancel', 'data': {'symbol': 'BTC', 'order_id': 123456789}},
    {
      'type': 'Create',
      'data': {
        'symbol': 'BTC',
        'side': 'bid',
        'price': Decimal('40000'),
        'amount': Decimal('0.001'),
        'tif': 'ALO',
        'reduce_only': False,
      },
    },
  ])
  for result in batch['results']:
    if not result['success']:
      print(result['error'])
```

## REST Or WebSocket

Orders can also go over the WebSocket connection that streams use. `batch` and `cancel_all` reply
the same either way, so they take `transport='ws'`. The other operations reply with different
fields, so their WebSocket versions are separate methods in `client.trading_ws`:

| Operation | REST | WebSocket |
| --- | --- | --- |
| Limit order | `orders.create_limit` | `trading_ws.create_limit` |
| Market order | `orders.create_market` | `trading_ws.create_market` |
| Edit | `orders.edit` | `trading_ws.edit` |
| Cancel | `orders.cancel` | `trading_ws.cancel` |
| Cancel all | `orders.cancel_all(...)` | `orders.cancel_all(..., transport='ws')` |
| Batch | `orders.batch(...)` | `orders.batch(..., transport='ws')` |

```python
from decimal import Decimal
from typed_pacifica import Pacifica

async with Pacifica.new() as client:
  placed = await client.trading_ws.create_limit({
    'symbol': 'BTC',
    'side': 'bid',
    'price': Decimal('40000'),
    'amount': Decimal('0.001'),
    'tif': 'ALO',
    'reduce_only': False,
  })
  print(placed['i'], placed['s'])
  await client.orders.cancel_all(
    {'all_symbols': True, 'exclude_reduce_only': False}, transport='ws'
  )
```

Stop orders, TWAP orders and order strategies go over REST only.

## Leverage

```python
from typed_pacifica import Pacifica

async with Pacifica.new() as client:
  await client.account.update_leverage('BTC', leverage=5)
```

With an open position in the market, leverage can only go up.
