# Place Orders

GMX has no matching engine. An order is a request that a keeper executes against a pool, at the
oracle price plus price impact. There are two ways to send one:

- **`express`**, on this page: you sign a message and GMX relays it. The fee is taken in tokens.
- **`classic`**: you send a transaction and pay its gas, without GMX's relayer. See
  [Use the Contracts](use-the-contracts.md#place-a-classic-order).

First set up a wallet and its token approvals: [Wallet Setup](../wallet-setup.md).

## Quote, Bound, Sign, Submit

`prepare` places nothing: it returns GMX's quote. `sign` signs **exactly what it is given** and
checks nothing against the market. A price, fee or minimum output that is too generous is signed as
it is, so bound them yourself.

The safest order is one you build from your own numbers. This one takes only the fees from the
quote, each with a limit:

```python
from typed_gmx import GMX
from typed_gmx.schemas import CreateOrderParams

ZERO = '0x' + '0' * 40
SYMBOL = 'ETH/USD [WETH-USDC.SG]'
MARKET = '0xb6fC4C9eB02C35A134044526C62bb15014Ac0Bcc'
WETH = '0x980B62Da83eFf3D4576C647993b0c1D7faf17c73'
USDC = '0x3253a335E7bFfB4790Aa4C25C4250d206E9b9773'

size = 20 * 10**30  # 20 USD
collateral = 10 * 10**6  # 10 USDC
max_execution_fee = 10**15  # 0.001 ETH, in wei
max_fee = 3 * 10**6  # 3 USDC, for the relay and the execution fee together

async with GMX.new(chain='arbitrum-sepolia') as client:
  quote = await client.api.orders.txns.prepare({
    'kind': 'increase', 'orderType': 'market', 'mode': 'express', 'from': client.address,
    'symbol': SYMBOL, 'direction': 'long', 'size': size, 'collateralToken': 'USDC.SG',
    'collateralToPay': {'token': 'USDC.SG', 'amount': collateral},
  })
  if quote['payloadType'] != 'typed-data':
    raise RuntimeError('Not an express quote')
  [quoted] = quote['payload']['batchParams']['createOrderParams']
  relay = quote['payload']['relayParams']
  execution_fee = int(quoted['orderPayload']['numbers']['executionFee'])
  fee = int(relay['fee']['feeAmount'])
  if execution_fee > max_execution_fee or fee > max_fee or relay['fee']['feeToken'] != USDC:
    raise RuntimeError('The fees are over the limit')

  # Your own price limit, from the oracle: at most 1% above, in the contract price format.
  tickers = await client.oracle.tickers()
  price = next(t['maxPrice'] for t in tickers if t['tokenAddress'] == WETH)
  order: CreateOrderParams = {
    'addresses': {
      'receiver': client.address, 'cancellationReceiver': ZERO, 'callbackContract': ZERO,
      'uiFeeReceiver': ZERO, 'market': MARKET, 'initialCollateralToken': USDC, 'swapPath': [],
    },
    'numbers': {
      'sizeDeltaUsd': size, 'initialCollateralDeltaAmount': collateral, 'triggerPrice': 0,
      'acceptablePrice': price * 101 // 100, 'executionFee': execution_fee,
      'callbackGasLimit': 0, 'minOutputAmount': 0, 'validFromTime': 0,
    },
    'orderType': 2, 'decreasePositionSwapType': 0, 'isLong': True,
    'shouldUnwrapNativeToken': False, 'autoCancel': False,
    'referralCode': '0x' + '0' * 64, 'dataList': [],
  }

  signed = client.sign(
    {'createOrderParamsList': [order]},
    fee={'feeToken': USDC, 'feeAmount': fee, 'feeSwapPath': relay['fee']['feeSwapPath']},
    oracle_tokens=relay['oracleParams']['tokens'],
    delayed=False,
  )
  result = await client.api.orders.txns.submit(signed)
  print(signed['requestId'], result['status'])
```

- `estimates.acceptablePrice` in the quote is the price **before** slippage, with 30 decimals. The
  limit GMX proposes is the `acceptablePrice` in `orderPayload`, in the
  [contract price format](../reference/numbers.md#two-price-formats) that `sign` takes.
- You may also copy the whole `orderPayload` into `sign`, after checking its numbers.
- `fee` pays the relay and every execution fee in the batch. An `executionFee` that is too low can
  leave the order waiting or make it fail.

## Set the Limits by Order Type

| `orderType` | Order | `triggerPrice` | `acceptablePrice` |
| - | - | - | - |
| `2` | Market increase | 0 | Your limit |
| `3`, `8` | Limit, stop increase | Yours | Your limit |
| `4` | Market decrease | 0 | Your limit |
| `5`, `6` | Take-profit, stop-loss | Yours | Your limit, or [none](../reference/numbers.md#special-values) |
| `0`, `1` | Market, limit swap | 0, or a price ratio | 0: `minOutputAmount` is the limit |

- Opening a long and closing a short buy: `acceptablePrice` is the most they pay. Opening a short
  and closing a long sell: it is the least they get.
- `prepare` works out the limit of a `limit` or `stop-market` order from the price now, not from its
  trigger, so a `stop-market` may never fill. Set it from your trigger. It gives take-profits it
  attaches, stop-losses and TWAP parts no limit at all.
- `minOutputAmount` protects swaps, also those through a `swapPath`. For a swap or an increase it
  is in the token's smallest unit; for a decrease, in USD with 30 decimals. 0 accepts any output.

One batch can hold several orders: an increase with its take-profit and stop-loss, for example. Know
what that means:

- If the increase is cancelled, the other two **stay open**, and can reduce or close another position
  with the same market, side and collateral.
- With a limit or stop increase they are live at once, before it fills. It is safer to place them once
  it has filled.

## Follow It

```python
import asyncio
from typed_gmx import GMX

request_id = '...'  # signed['requestId']

async with GMX.new(chain='arbitrum-sepolia', public=True) as client:
  while True:
    order = await client.api.orders.txns.status(request_id)
    print(order['status'], order.get('error'), order.get('cancellationReason'))
    if order['status'] in ('executed', 'cancelled', 'relay_failed', 'relay_reverted'):
      break
    await asyncio.sleep(2)
```

`relay_accepted` is not a fill. `created` means on chain and not executed: a limit order stays there
until its trigger, so follow it by its key in `orderKeys`, with `api.orders.get`.

A batch or a TWAP has **one** status: that of the first order that executes or is cancelled. The others
can still be open, so follow each key in `orderKeys`, with `api.orders.get` and `api.trades.list`.

## When the Outcome Is Unknown

Only on the **first** submission of a signed order do `BadRequest`, `AuthError` and `RateLimited`
mean that it was refused. After any other error, the order may still execute:

```python
import json
from pathlib import Path
from typed_gmx import AuthError, BadRequest, Error, GMX, RateLimited
from typed_gmx.api.orders.txns.submit import SignedOrder

async def place(client: GMX, signed: SignedOrder):
  """Submit it. `None` means unknown: it may be live."""
  Path(f'{signed["requestId"]}.json').write_text(json.dumps(signed))  # before sending
  try:
    return await client.api.orders.txns.submit(signed)
  except (BadRequest, AuthError, RateLimited):
    raise  # refused
  except Error:
    return None  # unknown
```

1. Keep asking for the `status`, on the same host. An error of `status` is not a refusal of the order:
   it raises `BadRequest` ("Transaction not found") for an order that has not arrived yet. Neither
   that, `prepared` nor `relay_unknown` proves that it never will.
2. You may send the **same** signed body again, to the same host. No error of a resend, and no
   `relay_failed` either, says what became of the first.
3. **Never sign the order again before its deadline has passed**, an hour by default (`deadline`).
   Even then, check `api.orders.list` and `api.trades.list` before you sign a replacement: an order
   it created may still be live, and the lists can lag a little. This also holds after `relay_reverted`. Only a
   [cancel](edit-and-cancel-orders.md#when-the-outcome-is-unknown) needs no wait.
