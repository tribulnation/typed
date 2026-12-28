# Provide Liquidity

A market's pool issues GM tokens (the market token itself), and a GLV vault holds GM tokens of
several markets. Reading yields needs nothing. Deposits and withdrawals are contract calls, sent
with `client.transactions`.

## Yields

```python
from typed_gmx import GMX

market = '0x70d95587d40A2caf56bd97485aB3Eec10Bee6336'  # ETH/USD [WETH-USDC]

async with GMX.new(public=True) as client:
  yields = await client.api.apy('30d')
  print(yields['markets'][market]['apy'])  # 0.05 is 5% per year

  pools = await client.api.yields.gm_pools('30d', pools=[market])
  for pool in pools['pools']:
    print(pool['feeApy'], pool['tradersPnlUsd'])  # traders' profit is the pool's loss
```

## Vaults and Earnings

```python
from typed_gmx import GMX

address = '0x...'

async with GMX.new(public=True) as client:
  for glv in (await client.oracle.glvs.list())['glvs']:
    print(glv['name'], glv['glvToken'])

  earned = await client.api.yields.gm_user_earnings(address)
  print({pool['marketToken']: pool['lifetimeFeeUsd'] / 10**30 for pool in earned['pools']})
  vaults = await client.indexer.resolvers.glv_user_earnings(address)
```

## Deposit

A deposit takes the tokens and the execution fee that the same transaction sent to `DepositVault`.
So its call goes in a `multicall`, after them:

```python
from typed_gmx import GMX
from typed_gmx.schemas import PriceRange

ZERO = '0x' + '0' * 40
owner = '0x...'
market = '0x70d95587d40A2caf56bd97485aB3Eec10Bee6336'  # ETH/USD [WETH-USDC]
amount = 100 * 10**6  # 100 USDC, the short token
execution_fee = 10**15  # in wei

async with GMX.new(public=True, rpc_url='https://arb1.arbitrum.io/rpc') as client:
  # What the deposit would mint now, minus 0.5%.
  tokens = await client.contracts.reader.get_market(market)
  prices: dict[str, PriceRange] = {
    t['tokenAddress']: {'min': t['minPrice'], 'max': t['maxPrice']}
    for t in await client.oracle.tickers()
  }
  minted = await client.contracts.reader.get_deposit_amount_out(
    tokens,
    prices={
      'indexTokenPrice': prices[tokens['indexToken']],
      'longTokenPrice': prices[tokens['longToken']],
      'shortTokenPrice': prices[tokens['shortToken']],
    },
    long_token_amount=0,
    short_token_amount=amount,
    ui_fee_receiver=ZERO,
    swap_pricing_type=3,  # a deposit
    include_virtual_inventory_impact=True,
  )

  router, vault = client.contracts.exchange_router, client.deployment.contracts['DepositVault']
  calls = [
    await router.send_wnt(vault, amount=execution_fee),
    await router.send_tokens(token=tokens['shortToken'], receiver=vault, amount=amount),
    await router.create_deposit({
      'addresses': {
        'receiver': owner,
        'callbackContract': ZERO,
        'uiFeeReceiver': ZERO,
        'market': market,
        'initialLongToken': tokens['longToken'],
        'initialShortToken': tokens['shortToken'],
        'longTokenSwapPath': [],
        'shortTokenSwapPath': [],
      },
      'minMarketTokens': minted * 995 // 1000,
      'shouldUnwrapNativeToken': False,
      'executionFee': execution_fee,
      'callbackGasLimit': 0,
      'dataList': [],
    }),
  ]
  transaction = await router.multicall([call['data'] for call in calls], value=execution_fee)
```

`minMarketTokens` is your only protection against a bad price: 0 accepts anything. An execution fee
under the minimum makes the transaction revert; what is left over is refunded.

[Approve the token](use-the-contracts.md#place-a-classic-order) first. Then sign and send the
transaction with `client.transactions`, as shown there, from a client with your wallet.

The other requests work the same way, each with its own vault:

| Request | Router | Vault |
| - | - | - |
| `create_deposit` | `exchange_router` | `DepositVault` |
| `create_withdrawal` | `exchange_router` | `WithdrawalVault` |
| `create_shift` | `exchange_router` | `ShiftVault` |
| `create_glv_deposit`, `create_glv_withdrawal` | `glv_router` | `GlvVault` |

A keeper executes the request a moment later. `cancel_deposit`, `cancel_withdrawal` and
`cancel_shift` take back one that is still pending, some minutes after the request.
