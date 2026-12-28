# Wallet Setup

GMX has no API keys and no accounts to open. Every read is public, by address, so a client without
a wallet is enough for all of them:

```python
from typed_gmx import GMX

async with GMX.new(public=True) as client:
  tickers = await client.api.markets.tickers()
```

A wallet is needed only to sign: `express` orders with `client.sign`, a subaccount's approval with
`client.sign_approval`, and your own transactions with `client.transactions`.

## Configure the Client

Put the wallet's private key in the environment:

```bash
# .env
GMX_PRIVATE_KEY="0x..."
```

```python
from dotenv import load_dotenv
from typed_gmx import GMX

load_dotenv()

async with GMX.new() as client:
  print(client.address)
  positions = await client.api.positions.list(client.address)
```

Or pass `private_key`, as hex or as an `eth_account` account. Without either, `GMX.new()` raises
`AuthError`. With `public=True` the environment is not read, and signing raises `AuthError`.

The key signs locally and is never sent.

## Before the First Order

1. Hold the collateral token on the client's chain, and enough of the token that pays the fee.
2. Hold a little of the chain's native token, for the gas of the approval. A `classic` order also
   takes its gas and execution fee from it.
3. Approve GMX's `Router` to spend what your orders will pay in. Each order uses up its part:

```python
import asyncio
from typed_gmx import GMX

usdc = '0xaf88d065e77c8cC2239327C5EDb3A432268e5831'  # on Arbitrum

async with GMX.new(rpc_url='https://arb1.arbitrum.io/rpc') as client:
  approval = await client.contracts.token.approve(usdc, amount=100 * 10**6)  # 100 USDC
  signed = await client.transactions.sign(approval)
  await client.transactions.send_signed(signed)
  while (receipt := await client.transactions.receipt(signed.hash)) is None:
    await asyncio.sleep(1)
  print(receipt['status'])  # '0x1': approved
```

The approval replaces the one before, and an `amount` of 0 ends it. If a step fails, see
[When the Outcome Is Unknown](how-to/use-the-contracts.md#when-the-outcome-is-unknown). To see what
is approved:

```python
from typed_gmx import GMX

async with GMX.new() as client:
  for token in await client.api.allowances(client.address, spender='router'):
    print(token['symbol'], token['allowance'] / 10**token['decimals'])
```

## Try It on the Testnet

`GMX.new(chain='arbitrum-sepolia')` uses GMX's deployment on Arbitrum Sepolia, with the same
calls: see [Chains & Nodes](reference/chains.md).

## Keep the Wallet's Key Apart

To run a bot without the account's own key, approve another wallet as its
[subaccount](how-to/trade-with-a-subaccount.md): it can only manage orders, until a date and for a
number of actions that you choose.
