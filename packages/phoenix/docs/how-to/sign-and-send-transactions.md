# Sign & Send Transactions

Everything that changes your account is a Solana transaction, in four steps:

1. **Build** instructions with `client.contract`. Nothing is sent.
2. **Sign** them with `client.transactions.sign`, and save the result.
3. **Send** the signed transaction. This does not wait for it.
4. **Read the receipt**, which says what happened.

## The Whole Flow

```python
import asyncio
import json
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path
from typed_phoenix import NetworkError, OrderPlaced, Phoenix

async with Phoenix.new() as client:
  exchange = await client.exchange.get()
  order = client.contract.orders.place_limit(
    exchange, 'SOL', side='bid', price=Decimal('55.00'), size=Decimal('0.1'), post_only='reject'
  )

  signed = await client.transactions.sign(order, compute_unit_price=50_000)
  Path('order.json').write_text(json.dumps(asdict(signed)))  # before sending

  try:
    await client.transactions.send_signed(signed)
  except NetworkError as error:
    print('It may have been sent:', error)

  while (receipt := await client.transactions.receipt(signed)) is None:
    if await client.transactions.expired(signed):
      break
    await asyncio.sleep(1)

  if receipt is None:
    print('It never landed and never will')
  elif receipt.error is not None:
    print('It landed and failed: only its fee was paid.', receipt.error)
  else:
    for event in receipt.events[0]:  # of the first instruction
      if isinstance(event, OrderPlaced):
        print('resting', event.price, event.sequence)
      else:
        print(event)
```

- `sign` has your node try the transaction first. One that would fail is not signed: `ApiError`
  is raised and its `code` is the program's error, such as `MarginInsufficient`. Passing
  `compute_unit_limit` skips the trial.
- `compute_unit_price` is the priority fee, in millionths of a lamport per compute unit. Without
  one, a busy network may drop the transaction.
- A transaction that succeeded does not mean that the order was placed. Look at the events:
  `OrderPlaced`, `OrderFilled`, `TradeSummary`, `OrderRejected`, `OrderResidualDiscarded`. Some
  can be about other traders: see
  [Read What Happened](place-and-manage-orders.md#read-what-happened).

## When the Outcome Is Unknown

A `NetworkError` from `send_signed`, a crash or a restart leaves you not knowing whether the
transaction ran. It is not a rejection. Go back to the one you saved:

```python
import asyncio
import json
from pathlib import Path
from typed_phoenix import ApiError, NetworkError, Phoenix, SignedTransaction

saved = SignedTransaction(**json.loads(Path('order.json').read_text()))

async with Phoenix.new() as client:
  while (receipt := await client.transactions.receipt(saved)) is None:
    if await client.transactions.expired(saved):
      print('It never ran: now you can sign a new one')
      break
    try:
      await client.transactions.send_signed(saved)  # the same one cannot run twice
    except (ApiError, NetworkError):
      pass  # says nothing about the earlier sending
    await asyncio.sleep(2)
  else:
    print(receipt.error or receipt.events)
```

1. **Read the receipt.** If there is one, it ran, and the receipt says how it ended.
2. **Send the same signed transaction again.** Solana runs it once at most.
3. **Sign a new one only when `expired` returns `True`.** Until then, both could run. That takes
   a minute or two: a transaction can land in about 150 blocks after signing.

Ask `expired` within a day. Later, a node may have dropped the history it needs.

## What Each Error Means

| From | Error | Meaning |
| - | - | - |
| `sign` | any | Nothing was sent |
| `send_signed` | `ApiError` | The node refused it, so it did not run, unless another client or an earlier process also sent it |
| `send_signed` | `NetworkError` | Unknown, unless `error.sent` is `False`: then nothing left |
| `receipt`, `expired` | any | Only the read failed: ask again |

## Several Instructions at Once

`sign` takes a list. Its instructions run in order and all succeed or none does:

```python
from decimal import Decimal
from typed_phoenix import Phoenix

async with Phoenix.new() as client:
  exchange = await client.exchange.get()
  signed = await client.transactions.sign([
    client.contract.orders.cancel_all(exchange, 'SOL'),
    client.contract.orders.place_limit(
      exchange, 'SOL', side='bid', price=Decimal('55.00'), size=Decimal('0.1')
    ),
  ])
```

`receipt.events` has one group for each.

An order that makes its instruction fail undoes the others too. If a `place_limit` with
`post_only='reject'` would trade at once, the cancel beside it does not happen either, and the old
orders stay. Only an order that is refused with an `OrderRejected` event, as `place_multi_limit`
does, leaves the rest in place.

## Two Equal Orders

The same instructions signed twice in quick succession can be the same transaction, with the same
`signature`: Solana runs it once, and nothing says that there is only one order. To place two equal
orders, give each its own `client_id`, or put both in one transaction.

## What `sign` Does Not Check

It signs what you give it. Instructions built by `client.contract` are made on your machine from
the addresses in `exchange.get()`. Those from the API (`trader.build_*`) are whatever the API
answered, so use a wallet that holds only what it trades with.
