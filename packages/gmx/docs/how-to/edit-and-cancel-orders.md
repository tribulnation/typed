# Edit & Cancel Orders

Open orders can be edited and cancelled in the same two ways as they are placed: `express`, on this
page, or [your own transaction](use-the-contracts.md#edit-or-cancel), which also works while GMX's
relayer is down.

## Changes Are Delayed

On Arbitrum, Avalanche and the testnet, an edit or a cancel of a limit, stop, take-profit or TWAP
order is only **requested**, and takes effect some seconds later. Until then **the order can still
execute as it was**. So a cancel that was submitted, relayed or even `created` is not a cancel yet:
read its [outcome](#know-how-it-ended).

- Sign such a change with `delayed=True`: it goes to another contract. MegaETH has no delay, and
  `sign` raises `LogicError` there.
- Market orders cannot be edited. They can be cancelled five minutes after they were created, with
  `delayed=False`, and never in the same batch as a delayed change.
- An order takes one pending change at a time.

## Cancel

```python
from typed_gmx import GMX

USDC = '0x3253a335E7bFfB4790Aa4C25C4250d206E9b9773'
max_fee = 10**6  # 1 USDC
order_key = '0x...'

async with GMX.new(chain='arbitrum-sepolia') as client:
  quote = await client.api.orders.txns.prepare_cancel(
    {'mode': 'express', 'from': client.address, 'orderIds': [order_key]}
  )
  if quote['payloadType'] != 'typed-data':
    raise RuntimeError('Not an express quote')
  relay = quote['payload']['relayParams']
  fee = int(relay['fee']['feeAmount'])
  if fee > max_fee or relay['fee']['feeToken'] != USDC:
    raise RuntimeError('The fee is over the limit')

  signed = client.sign(
    {'cancelOrderKeys': [order_key]},
    fee={'feeToken': USDC, 'feeAmount': fee, 'feeSwapPath': relay['fee']['feeSwapPath']},
    oracle_tokens=relay['oracleParams']['tokens'],
    delayed=True,
    request_id=quote['requestId'],  # needed to know how it ended
  )
  await client.api.orders.txns.submit(signed)
```

`{'all': True}` instead of `orderIds` quotes a cancel of every open order, take-profits and
stop-losses included. With an increase still open, name the orders instead: the increase could
fill and leave a position without them. `sign` never cancels all: it takes the keys.

Several cancels in one batch succeed or fail together. If one of the orders executes or is cancelled
first, the batch fails and the others stay open: list the orders again and cancel the rest.

## Know How It Ended

Sign with the quote's `requestId`, as above: GMX reports the outcome of a change only for an id that
it prepared. With any other the change still takes effect, but there is no `orderChange`.

`status` stays `created` even once the change is done, so do not wait for it to move on: read the
`outcome` of each order.

```python
from typed_gmx import GMX

request_id = '...'  # signed['requestId']

async with GMX.new(chain='arbitrum-sepolia', public=True) as client:
  status = await client.api.orders.txns.status(request_id)
  print(status['status'], status.get('error'))
  if 'orderChange' in status:
    for order in status['orderChange']['orders']:
      print(order['orderKey'], order.get('outcome', 'not in effect'))
```

| `outcome` | Meaning |
| - | - |
| absent | Not in effect: the order can execute |
| `cancelled` | The order is cancelled |
| `applied` | The edit took effect. The order may have ended since: see `orderExists` |
| `executed` | The order executed first, or in the same block as the edit |

After `relay_failed` or `relay_reverted` this attempt changed nothing. The order may still be open, or
it may have **executed or been cancelled first**: list the orders again and check the position, then
follow [the rules below](#when-the-outcome-is-unknown).

An order that is no longer in `api.orders.list` was cancelled **or executed**: check the position
before you replace it. While a change is pending, `orders.get` shows it as `pendingChange` (`1`
cancel, `2` edit) and `pendingEffectiveAt`.

## Edit

An edit replaces every value of the order, so start from the current ones. `orders.get` returns
prices in the contract format, which is what `sign` takes:

```python
from typed_gmx import GMX

USDC = '0x3253a335E7bFfB4790Aa4C25C4250d206E9b9773'
max_fee = 10**6  # 1 USDC
max_top_up = 10**15  # wei
order_key = '0x...'

async with GMX.new(chain='arbitrum-sepolia') as client:
  order = await client.api.orders.get(order_key)
  size = order['sizeDeltaUsd'] // 2

  quote = await client.api.orders.txns.prepare_edit(
    'express', from_=client.address, order_ids=[order_key], new_size=size
  )
  if quote['payloadType'] != 'typed-data':
    raise RuntimeError('Not an express quote')
  relay = quote['payload']['relayParams']
  fee = int(relay['fee']['feeAmount'])
  top_up = quote.get('delayedOrderChange', {}).get('executionFeeTopUp', 0)
  if fee > max_fee or relay['fee']['feeToken'] != USDC or top_up > max_top_up:
    raise RuntimeError('The fees are over the limit')

  signed = client.sign(
    {
      'updateOrderParamsList': [{
        'key': order_key,
        'sizeDeltaUsd': size,
        'acceptablePrice': order['acceptablePrice'],
        'triggerPrice': order['triggerPrice'],
        'minOutputAmount': order['minOutputAmount'],
        'validFromTime': order['validFromTime'],
        'decreasePositionSwapType': order['decreasePositionSwapType'],
        'autoCancel': order['autoCancel'],
        'executionFeeIncrease': top_up,
      }]
    },
    fee={'feeToken': USDC, 'feeAmount': fee, 'feeSwapPath': relay['fee']['feeSwapPath']},
    oracle_tokens=relay['oracleParams']['tokens'],
    delayed=True,
    request_id=quote['requestId'],  # needed to know how it ended
  )
  await client.api.orders.txns.submit(signed)
```

- `prepare_edit` takes prices with 30 decimals, unlike `orders.get` and `sign`. GMX does not refuse
  an unconverted price: see [Two Price Formats](../reference/numbers.md#two-price-formats).
- A new trigger usually needs a new `acceptablePrice`.
- A delayed edit pays its keeper from the order's own execution fee. `executionFeeIncrease` makes up
  for it, and a frozen order has none left and needs a whole one.
- A delayed edit cannot change `autoCancel`: pass its current value.

## When the Outcome Is Unknown

After a cancel that failed or got no clear answer, read `api.orders.list` again and sign a new cancel
for what is still open. **There is no need to wait** for the deadline of the first: a repeated cancel
opens and closes nothing.

An edit can still take effect until its deadline, over a newer one: read the order again before you
sign other values. For a batch with new orders, the rules of
[Place Orders](place-orders.md#when-the-outcome-is-unknown) apply.
