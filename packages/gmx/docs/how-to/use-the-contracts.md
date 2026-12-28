# Use the Contracts

`client.contracts` calls GMX's contracts directly, and `client.transactions` signs and sends what it
builds. Both use only [your own node](../reference/chains.md#your-node), so you can trade
[while GMX's API or relayer is down](#when-gmxs-api-is-down).

## Read

```python
from typed_gmx import GMX

account = '0x...'

async with GMX.new(public=True, rpc_url='https://arb1.arbitrum.io/rpc') as client:
  markets = await client.contracts.reader.get_markets(start=0, end=20)
  orders = await client.contracts.reader.get_account_orders(account, start=0, end=20)
  positions = await client.contracts.reader.get_account_positions(account, start=0, end=20)
```

Calls that value something take prices, in the format that `client.oracle.tickers()` returns:

```python
from typed_gmx import GMX
from typed_gmx.schemas import MarketPrices, PriceRange

market = '0x70d95587d40A2caf56bd97485aB3Eec10Bee6336'  # ETH/USD [WETH-USDC]

async with GMX.new(public=True, rpc_url='https://arb1.arbitrum.io/rpc') as client:
  tokens = await client.contracts.reader.get_market(market)
  prices: dict[str, PriceRange] = {
    t['tokenAddress']: {'min': t['minPrice'], 'max': t['maxPrice']}
    for t in await client.oracle.tickers()
  }
  market_prices: MarketPrices = {
    'indexTokenPrice': prices[tokens['indexToken']],
    'longTokenPrice': prices[tokens['longToken']],
    'shortTokenPrice': prices[tokens['shortToken']],
  }
  info = await client.contracts.reader.get_market_info(market_prices, market_key=market)
```

A contract that refuses a read raises `ApiError`, with the name of its error as `code`.

## Place a `classic` Order

First approve GMX's `Router` to spend what your orders will pay in: each order uses up its part, and a
new approval replaces what is left. Hold some native token too, for gas and the execution fee.

```python
import asyncio
from typed_gmx import GMX

usdc = '0x3253a335E7bFfB4790Aa4C25C4250d206E9b9773'  # USDC.SG
node = 'https://sepolia-rollup.arbitrum.io/rpc'

async with GMX.new(chain='arbitrum-sepolia', rpc_url=node) as client:
  approval = await client.contracts.token.approve(usdc, amount=10 * 10**6)
  signed = await client.transactions.sign(approval)
  await client.transactions.send_signed(signed)
  while (receipt := await client.transactions.receipt(signed.hash)) is None:
    await asyncio.sleep(1)
  print(receipt['status'])  # '0x1': approved
```

Then build the order from your own numbers, sign it, **save the signed bytes** and send them. This
buys when BTC is 10% cheaper:

```python
import asyncio
import json
from dataclasses import asdict
from pathlib import Path
from typed_gmx import GMX
from typed_gmx.schemas import CreateOrderParams

ZERO = '0x' + '0' * 40
MARKET = '0x3A83246bDDD60c4e71c91c10D9A66Fd64399bBCf'  # BTC/USD [BTC-USDC.SG]
BTC = '0xF79cE1Cf38A09D572b021B4C5548b75A14082F12'
USDC = '0x3253a335E7bFfB4790Aa4C25C4250d206E9b9773'
ORDER_CREATED = '0xa7427759bfd3b941f14e687e129519da3c9b0046c5b9aaa290bb1dede63753b3'

node = 'https://sepolia-rollup.arbitrum.io/rpc'
collateral = 10 * 10**6  # 10 USDC
execution_fee = 10**15  # 0.001 ETH, in wei

async with GMX.new(chain='arbitrum-sepolia', rpc_url=node) as client:
  tickers = await client.oracle.tickers()
  trigger = next(t['minPrice'] for t in tickers if t['tokenAddress'] == BTC) * 90 // 100
  order: CreateOrderParams = {
    'addresses': {
      'receiver': client.address, 'cancellationReceiver': ZERO, 'callbackContract': ZERO,
      'uiFeeReceiver': ZERO, 'market': MARKET, 'initialCollateralToken': USDC, 'swapPath': [],
    },
    'numbers': {
      'sizeDeltaUsd': 20 * 10**30, 'initialCollateralDeltaAmount': collateral,
      'triggerPrice': trigger, 'acceptablePrice': trigger * 101 // 100,
      'executionFee': execution_fee, 'callbackGasLimit': 0, 'minOutputAmount': 0,
      'validFromTime': 0,
    },
    'orderType': 3, 'decreasePositionSwapType': 0, 'isLong': True,
    'shouldUnwrapNativeToken': False, 'autoCancel': False,
    'referralCode': '0x' + '0' * 64, 'dataList': [],
  }
  # The order takes the fee and the collateral that the same transaction paid to the vault.
  router, vault = client.contracts.exchange_router, client.deployment.contracts['OrderVault']
  calls = [
    await router.send_wnt(vault, amount=execution_fee),
    await router.send_tokens(token=USDC, receiver=vault, amount=collateral),
    await router.create_order(order),
  ]
  transaction = await router.multicall([call['data'] for call in calls], value=execution_fee)

  nonce = await client.transactions.nonce()
  signed = await client.transactions.sign(transaction, nonce=nonce)
  Path(f'{signed.hash}.json').write_text(json.dumps({'nonce': nonce, **asdict(signed)}))
  await client.transactions.send_signed(signed)
  while (receipt := await client.transactions.receipt(signed.hash)) is None:
    await asyncio.sleep(1)
  if receipt['status'] != '0x1':
    raise RuntimeError('Reverted: there is no order')
  created = next(log for log in receipt['logs'] if log['topics'][1:2] == [ORDER_CREATED])
  print('key', created['topics'][2])
```

- `sign` refuses a transaction that would fail, but does not check your prices or sizes. Other orders
  have [other limits](place-orders.md#set-the-limits-by-order-type): a market order is `orderType` 2,
  with a `triggerPrice` of 0 and an `acceptablePrice` from the price now: `price * 101 // 100` for a long.
- `value` is what the `send_wnt` calls add up to. **Anything above is lost.**
- An [execution fee](../reference/chains.md#execution-fee) under the minimum is refused.

### See How It Ended

Status `0x1` means that the order was **placed, not executed**. GMX's keepers execute or cancel it
in a later transaction. Until then your node shows it:

```python
from typed_gmx import GMX

key = '0x...'  # printed above
node = 'https://sepolia-rollup.arbitrum.io/rpc'

async with GMX.new(chain='arbitrum-sepolia', public=True, rpc_url=node) as client:
  order = await client.contracts.reader.get_order(key)
  if int(order['addresses']['account'], 16) == 0:
    print('gone: executed or cancelled')
  elif order['flags']['isFrozen']:
    print('frozen: it failed to execute, and waits for an edit or a cancel')
  else:
    print('waiting', order['numbers'])
```

If it is gone, compare the position's size with the one before: an executed order changed it. A
public node can lag and not show a new order yet: **read again before you place another**.

## Edit or Cancel

| Order | Chain | Router |
| - | - | - |
| Limit, stop, take-profit, TWAP | Arbitrum, Avalanche, testnet | `order_change_router`, [delayed](edit-and-cancel-orders.md#changes-are-delayed) |
| Limit, stop, take-profit, TWAP | MegaETH | `exchange_router` |
| Market, cancel only, after five minutes | All | `exchange_router` |

An edit replaces every value, so start from the current ones. The order's execution fee pays for it:
add to that in the same transaction, right before the edit.

```python
import asyncio
from typed_gmx import GMX

key = '0x...'
top_up = 10**15  # wei
node = 'https://sepolia-rollup.arbitrum.io/rpc'

async with GMX.new(chain='arbitrum-sepolia', rpc_url=node) as client:
  order = await client.contracts.reader.get_order(key)
  numbers = order['numbers']
  router = client.contracts.order_change_router
  calls = [
    await router.send_wnt(client.deployment.contracts['OrderVault'], amount=top_up),
    await router.update_order(
      key,
      size_delta_usd=numbers['sizeDeltaUsd'] // 2,
      acceptable_price=numbers['acceptablePrice'],
      trigger_price=numbers['triggerPrice'],
      min_output_amount=numbers['minOutputAmount'],
      valid_from_time=numbers['validFromTime'],
      decrease_position_swap_type=numbers['decreasePositionSwapType'],
      auto_cancel=order['flags']['autoCancel'],
    ),
  ]
  transaction = await router.multicall([call['data'] for call in calls], value=top_up)
  nonce = await client.transactions.nonce()
  signed = await client.transactions.sign(transaction, nonce=nonce)  # save both, as above
  await client.transactions.send_signed(signed)
  while (receipt := await client.transactions.receipt(signed.hash)) is None:
    await asyncio.sleep(1)
  print(receipt['status'])  # '0x1': requested
```

A cancel needs neither prices nor a fee:

```python
import asyncio
from typed_gmx import GMX

key = '0x...'
node = 'https://sepolia-rollup.arbitrum.io/rpc'

async with GMX.new(chain='arbitrum-sepolia', rpc_url=node) as client:
  transaction = await client.contracts.order_change_router.cancel_order(key)
  nonce = await client.transactions.nonce()
  signed = await client.transactions.sign(transaction, nonce=nonce)  # save both, as above
  await client.transactions.send_signed(signed)
  while (receipt := await client.transactions.receipt(signed.hash)) is None:
    await asyncio.sleep(1)
  print(receipt['status'])  # '0x1': requested
```

Until `get_order` [shows the change](#see-how-it-ended), the order can execute as it was. Wait for that
before the next one. Several edits in one transaction need a `send_wnt` before each.

## Close a Position

A close is a market decrease of exactly the position's `sizeInUsd`:

```python
import asyncio
from typed_gmx import GMX

ZERO = '0x' + '0' * 40
MARKET = '0x3A83246bDDD60c4e71c91c10D9A66Fd64399bBCf'  # BTC/USD [BTC-USDC.SG]
BTC = '0xF79cE1Cf38A09D572b021B4C5548b75A14082F12'
USDC = '0x3253a335E7bFfB4790Aa4C25C4250d206E9b9773'
ORDER_CREATED = '0xa7427759bfd3b941f14e687e129519da3c9b0046c5b9aaa290bb1dede63753b3'

node = 'https://sepolia-rollup.arbitrum.io/rpc'
execution_fee = 10**15  # wei

async with GMX.new(chain='arbitrum-sepolia', rpc_url=node) as client:
  positions = await client.contracts.reader.get_account_positions(client.address, start=0, end=100)
  [size] = [
    p['numbers']['sizeInUsd'] for p in positions
    if p['addresses']['market'] == MARKET and p['addresses']['collateralToken'] == USDC
    and p['flags']['isLong']
  ]
  tickers = await client.oracle.tickers()
  price = next(t['minPrice'] for t in tickers if t['tokenAddress'] == BTC)
  router, vault = client.contracts.exchange_router, client.deployment.contracts['OrderVault']
  calls = [
    await router.send_wnt(vault, amount=execution_fee),
    await router.create_order({
      'addresses': {
        'receiver': client.address, 'cancellationReceiver': ZERO, 'callbackContract': ZERO,
        'uiFeeReceiver': ZERO, 'market': MARKET, 'initialCollateralToken': USDC, 'swapPath': [],
      },
      'numbers': {
        'sizeDeltaUsd': size, 'initialCollateralDeltaAmount': 0, 'triggerPrice': 0,
        'acceptablePrice': price * 99 // 100, 'executionFee': execution_fee,
        'callbackGasLimit': 0, 'minOutputAmount': 0, 'validFromTime': 0,
      },
      'orderType': 4, 'decreasePositionSwapType': 0, 'isLong': True,
      'shouldUnwrapNativeToken': False, 'autoCancel': False,
      'referralCode': '0x' + '0' * 64, 'dataList': [],
    }),
  ]
  transaction = await router.multicall([call['data'] for call in calls], value=execution_fee)
  nonce = await client.transactions.nonce()
  signed = await client.transactions.sign(transaction, nonce=nonce)  # save both, as above
  await client.transactions.send_signed(signed)
  while (receipt := await client.transactions.receipt(signed.hash)) is None:
    await asyncio.sleep(1)
  if receipt['status'] != '0x1':
    raise RuntimeError('Reverted: there is no order')
  created = next(log for log in receipt['logs'] if log['topics'][1:2] == [ORDER_CREATED])
  print('key', created['topics'][2])
```

For a short, turn `isLong` around in both places, and pay at most `t['maxPrice']` times `101 // 100`.

A long's profit is paid in the long token, here BTC. `decreasePositionSwapType` 1 swaps it into the
collateral, and `acceptablePrice` does **not** limit that swap: `minOutputAmount` can limit the whole
payout, in USD.

## When the Outcome Is Unknown

After any error of `send_signed`, or while there is no receipt, the transaction may still be mined.
Send the **same** bytes again: they cannot execute twice.

```python
import json
from pathlib import Path
from typed_gmx import GMX, SignedTransaction

saved = json.loads(Path('0x....json').read_text())
signed = SignedTransaction(raw=saved['raw'], hash=saved['hash'])
node = 'https://sepolia-rollup.arbitrum.io/rpc'

async with GMX.new(chain='arbitrum-sepolia', rpc_url=node) as client:
  if await client.transactions.receipt(signed.hash) is None:
    await client.transactions.send_signed(signed)
```

- **Do not sign it again with a new nonce**: both could execute. A signed transaction never expires.
- To replace it, pass the saved nonce: `sign(transaction, nonce=saved['nonce'])`. At most one of the
  two is mined: save both and look for both receipts.
- Status `0x0` means that it reverted: nothing happened, but the gas is spent. You can sign anew.

## When GMX's API Is Down

Approving, opening, editing, cancelling and closing need only your node and this data:

| Data | Where |
| - | - |
| Price | `client.oracle`, on another host than the API, or its fallback: `urls={'oracle': 'https://arbitrum-api-fallback.gmxinfra2.io'}`, or [another chain's](https://docs.gmx.io/docs/api/rest-api/fallback-urls/). Or an exchange's USD price: `int(Decimal('1594.87') * 10**(30 - decimals))` |
| Decimals of the index token | `client.oracle.tokens()`. They are fixed: note them beforehand |
| Execution fee | [The gas price times GMX's gas units](../reference/chains.md#execution-fee) |
| Market and its tokens | `contracts.reader.get_markets` |
| Order key and values | The receipt, or `contracts.reader.get_account_orders` |
| Position size | `contracts.reader.get_account_positions` |

Your price only sets the limit: orders execute at the oracle's.

**GMX's keepers have no replacement.** If they are down too, nothing executes: no opens, no closes,
no stop-losses. After some five minutes you can still cancel a market order, and anyone can complete a
delayed change on [GMX's `OrderChangeHandler`](https://docs.gmx.io/docs/api/contracts/exchange-router/),
a call that this client does not build.

## Claim Funding

```python
from typed_gmx import GMX

market = '0x70d95587d40A2caf56bd97485aB3Eec10Bee6336'
usdc = '0xaf88d065e77c8cC2239327C5EDb3A432268e5831'

async with GMX.new(rpc_url='https://arb1.arbitrum.io/rpc') as client:
  claim = await client.contracts.exchange_router.claim_funding_fees(
    markets=[market], tokens=[usdc], receiver=client.address
  )
```

Sign and send it as above. `markets` and `tokens` go in pairs. What is claimable is in each position
of `api.positions.list`.
