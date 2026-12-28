# Open an Account

Trading needs a Phoenix account, which belongs to your wallet and lives on the chain. The easiest
way is the app at [phoenix.trade](https://phoenix.trade): if you opened one there, go to
[the deposit](#deposit).

Before you start: a [key and a node](../authenticated-setup.md), and SOL in the wallet for the
fees and the deposits of the accounts created. On a local copy of Phoenix, registering took 0.04 SOL.

## Register

Phoenix must sign the registration too. So its API builds the instructions, you sign first, and
the API adds its signature and sends the transaction.

```python
import asyncio
from typed_phoenix import ApiError, NetworkError, Phoenix, ValidationError

async with Phoenix.new() as client:
  wallet = client.credentials.authority
  assert wallet is not None
  exchange = await client.exchange.get()
  built = await client.exchange.build_register_trader(
    trader_authority=wallet, tx_fee_payer=wallet
  )

  # `sign` signs whatever it is given: check that this is a registration and nothing else.
  phoenix = Phoenix.new(authority=built['traderOnboarder'])
  expected = [
    client.contract.accounts.register(exchange),
    phoenix.contract.accounts.onboard(exchange, wallet),
  ]
  if built['instructions'] != expected:
    raise SystemExit('Not a registration: do not sign it')

  signed = await client.transactions.sign(built['instructions'], partial=True)
  print(signed)  # save it
  try:
    await client.exchange.submit_register_trader(
      transaction=signed.raw, trader_authority=wallet, tx_fee_payer=wallet
    )
  except (ApiError, NetworkError, ValidationError) as error:
    print('Phoenix may still have sent it:', error)

  while (receipt := await client.transactions.receipt(signed)) is None:
    if await client.transactions.expired(signed):
      raise SystemExit('It never landed: you can start again')
    await asyncio.sleep(2)
  print(receipt.error or 'registered')
```

`partial=True` allows Phoenix's signature to be missing. Without it, `sign` refuses.

This way needs no referral code. This guide does not cover opening an account with one.

## Deposit

```python
from decimal import Decimal
from typed_phoenix import Phoenix

async with Phoenix.new() as client:
  exchange = await client.exchange.get()
  deposit = client.contract.collateral.deposit(exchange, Decimal(20))  # USDC
  signed = await client.transactions.sign(deposit)
```

Save it, send it and follow it as in [Sign & Send Transactions](sign-and-send-transactions.md).

## Check It

```python
from typed_phoenix import Phoenix

async with Phoenix.new() as client:
  exchange = await client.exchange.get()
  margin = await client.contract.views.margin(exchange)
  print(margin.collateral)
```

Three errors are common at first, all an `ApiError`:

| `error.code` | Meaning |
| - | - |
| `IllegalOwner`, from `contract.views` | The wallet has no Phoenix account yet |
| `InvalidAccountData`, from `sign` with an order | The same |
| `InvalidAccountForFee`, from `sign` | The wallet that signs has no SOL to pay the fee |

Then [place an order](place-and-manage-orders.md).

The calls that open an account have not been tried on mainnet with this client. The
registration has run against Phoenix's programs on a local copy.
