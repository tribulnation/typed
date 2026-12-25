# Trade Through the Contract

`client.contract` builds market orders itself, without the Trading API: an open, a whole or
partial close, and the cancel of an order that timed out. Your node (`rpc_url`) checks and
sends them, and tells how they ended. It works on Arbitrum and its testnet.

Before the first order, delegate and fund the agent and approve the collateral
([First Trade Checklist](place-and-manage-orders.md#first-trade-checklist)). The agent needs
the on-chain delegation, not a registration with the API: the API's limits (`scope`) do not
apply here.

## Open a Position

```python
import asyncio
from decimal import Decimal
from typed_gtrade import Filled, GTrade

trader = '0x...'  # the wallet with the collateral

async with GTrade.new(rpc_url='https://arb1.arbitrum.io/rpc') as client:
  contract = client.contract
  prices = await client.trading.markets.prices()
  mark = next(row['mark'] for row in prices if row['market'] == 'ETH/USD')
  state = await contract.state(trader)
  call = contract.open_trade(
    state,
    pair_index=1,                  # ETH/USD, from `trading.markets.list`
    long=True,
    collateral=20_000_000,         # 20 USDC, in millionths
    leverage=Decimal(2),
    expected_price=mark,
    max_slippage=Decimal('0.5'),   # percent
  )
  signed = await client.transactions.sign(call)  # save it before sending
  await client.transactions.send_signed(signed)

  while (receipt := await contract.receipt(signed.hash)) is None:
    await asyncio.sleep(0.5)
  order = contract.placed(receipt)
  if order is not None:
    last_pending = order.block
    while True:
      state = await contract.state(trader, since=state)
      if any(row.index == order.index for row in state.pending):
        last_pending = state.block
      elif state.block >= order.block:
        break
      await asyncio.sleep(0.5)
    result = await contract.result(order, from_block=last_pending, to_block=state.block)
    if isinstance(result, Filled):
      print(result.trade_index, result.price, result.size)
    elif result is not None:
      print(result.status, result.reason)  # 'canceled', 'SLIPPAGE'
```

- `sign` runs the call on the node first. When the contract refuses it, nothing is signed and
  `ApiError.code` names its reason: `InsufficientCollateral`, `DelegateNotApproved`,
  `WrongLeverage`...
- Amounts are exact: one with too many decimals raises `ValueError`, and none is rounded.
- The contract takes collateral, not a size: the size is `collateral` times `leverage`, in
  USD, over the fill price.
- A transaction can be mined and the order still be cancelled a second later, by the oracle's
  answer. `result` tells which. `None` means that the order did not end in those blocks, not
  that it failed.

## Close All or Part of It

```python
from decimal import Decimal
from typed_gtrade import GTrade

async with GTrade.new(rpc_url='https://arb1.arbitrum.io/rpc') as client:
  state = await client.contract.state('0x...')
  position = state.trades[0]
  whole = client.contract.close_trade(
    state, index=position.index, expected_price=Decimal('1532.46'), max_slippage=Decimal('0.5'),
  )
  third = client.contract.decrease_position(
    state, index=position.index, collateral=position.collateral // 3,
    expected_price=Decimal('1532.46'), max_slippage=Decimal('0.5'),
  )
```

Sign, send and follow one of them as above. Both store `max_slippage` on the position first,
in the same transaction: it bounds this close and later ones.

## Reclaim an Order That Timed Out

When the oracle does not answer, the order stays in `state.pending` and an open's collateral
stays in the contract. Cancel it once `timeout_blocks` (200 on Arbitrum, about 50 seconds)
have passed: before, the contract answers `WaitTimeout`. Until the cancel is mined, the order
can still fill.

```python
from typed_gtrade import GTrade

async with GTrade.new(rpc_url='https://arb1.arbitrum.io/rpc') as client:
  state = await client.contract.state('0x...')
  for order in state.pending:
    if state.block > order.created_block + state.timeout_blocks:
      call = client.contract.cancel_after_timeout(state, order_index=order.index)
      signed = await client.transactions.sign(call)
      await client.transactions.send_signed(signed)
```

## Find an Order After a Restart

Pass 16 bytes of your own as `reference`. They travel after the call, where the contract does
not read them, so a program that lost its memory can tell which orders it sent:

```python
from typed_gtrade import GTrade

async with GTrade.new(rpc_url='https://arb1.arbitrum.io/rpc') as client:
  trader = '0x...'
  state = await client.contract.state(trader)
  for order in await client.contract.orders(state, from_block=state.block - 5000):
    print(order.index, await client.contract.reference(order.transaction))
```

`orders` raises `NetworkError` when the node's logs lack one of the trader's orders. One still on its
way is not among them: sign the next one with `transactions.nonce(block=state.block)`, and at most
one of the two can run.

## When gTrade Upgrades Its Contract

`state` compares the code behind every function used here with what this version of the client
knows. After an upgrade, `open_trade` raises `LogicError` until you update the client.
Closes and cancels still work, with a logged warning, while the contract has the functions they
call;
`sign` still runs each one on the node first.

## What an Order Costs in Calls

| Step | Calls to the node |
| - | - |
| `contract.state` before the order | 1, with the last state as `since` |
| `transactions.sign` | 1, plus 1 for the nonce and 1 for the fee unless you pass them |
| `transactions.send_signed` | 1 |
| `contract.receipt` | 1 to 3 |
| `contract.state` until it ends | 1 to 3 |
| `contract.result` | 1, over a few blocks |

Pass the last state as `since`. Without it, `state` has to look for what is open among all the
trader ever placed, newest first: one more call, and another for every 500 closed trades since
the oldest open one.

That is about 8 for an order that fills in 2 or 3 seconds. `orders` and `result` read logs, and some
hosted nodes limit those to as few as 10 blocks per call on their free plans.
