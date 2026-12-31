# Manage Collateral

USDC is the main collateral. Phoenix also accepts SOL and some tokens. These methods build
instructions: save, send and follow each one as in
[Sign & Send Transactions](sign-and-send-transactions.md).

## Deposit and Withdraw USDC

```python
from decimal import Decimal
from typed_phoenix import Phoenix

async with Phoenix.new() as client:
  exchange = await client.exchange.get()
  build = client.contract.collateral
  signed = await client.transactions.sign(build.deposit(exchange, Decimal(20)))
```

```python
from typed_phoenix import Phoenix

async with Phoenix.new() as client:
  exchange = await client.exchange.get()
  margin = await client.contract.views.margin(exchange)
  if margin.withdrawable > 0:
    withdrawal = client.contract.collateral.withdraw(exchange, margin.withdrawable)
    signed = await client.transactions.sign(withdrawal)
```

The money goes to the wallet that owns the account, never to another address, and only that
wallet's key can sign a withdrawal.

Phoenix limits how much leaves the exchange over time. Past the limit a withdrawal would wait in a
queue; the transaction then fails, and the money stays in the account. Try again later.
`with_fee=True` pays the exchange's withdrawal fee, from the collateral that is left.

## SOL

```python
from decimal import Decimal
from typed_phoenix import Phoenix

async with Phoenix.new() as client:
  exchange = await client.exchange.get()
  build = client.contract.collateral
  signed = await client.transactions.sign(build.deposit_sol(exchange, Decimal('0.5')))
```

`withdraw_sol(exchange, Decimal('0.5'))` takes it back. SOL counts for less than its full value as margin.
Keep some in the wallet to pay the fees.

## Other Tokens

```python
from decimal import Decimal
from typed_phoenix import Phoenix

async with Phoenix.new() as client:
  exchange = await client.exchange.get()
  accepted = await client.exchange.collateral_assets()
  bitcoin = next(asset for asset in accepted['assets'] if asset['symbol'] == 'cbBTC')
  deposit = client.contract.collateral.deposit_spot(exchange, bitcoin, Decimal('0.001'))
  signed = await client.transactions.sign(deposit)
```

`withdraw_spot` takes it back. Each asset has a limit, for you and for the whole exchange. What goes
over it does not count as collateral; withdraw it with the amount `'excess'`.

## Isolated Accounts

Subaccount `0` is cross margin. Any other is isolated and holds one position. Open one, fund it
from cross margin, and pass its number to your orders:

```python
from decimal import Decimal
from typed_phoenix import Phoenix

async with Phoenix.new() as client:
  exchange = await client.exchange.get()
  accounts, collateral = client.contract.accounts, client.contract.collateral
  signed = await client.transactions.sign([
    accounts.register(exchange, max_positions=1, subaccount=1),  # only the first time
    accounts.sync_from_parent(exchange, subaccount=1),
    collateral.transfer(exchange, Decimal(5), source=0, destination=1),
  ])
```

`transfer_to_parent(exchange, subaccount=1)` brings all of it back once the position is closed.
While there is a position it does nothing.

## Swap

Phoenix's API can build a swap between USDC, SOL and other assets inside the account:

```python
from decimal import Decimal
from typed_phoenix import Phoenix

async with Phoenix.new() as client:
  wallet = client.credentials.authority
  assert wallet is not None
  swap = await client.trader.build_collateral_swap({
    'authority': wallet, 'assetIn': 'sol', 'assetOut': 'quote',
    'quantity': Decimal('0.1'), 'slippageBps': 50,
  })
  print(swap['expectedAmountOutAtoms'], swap['minAmountOutAtoms'])  # millionths of a USDC
  signed = await client.transactions.sign(swap)
```

**`sign` does not check this transaction.** The API builds all of it, and it could hold anything
that your key can sign, such as a transfer out of the wallet. Use this only with a wallet that
holds nothing but what it trades with.

No swap has been built for a real account with this client yet: a wallet without one gets a
`BadRequest`.

The wallet's [separate trading key](trade-with-a-separate-key.md) can swap too, at any price, unless
`accounts.update_preferences(exchange, position_authority_swap=False)` turned that off.

## History

```python
from typed_phoenix import Phoenix

wallet = '...'  # any wallet's address

async with Phoenix.new(public=True) as client:
  totals = await client.trader.collateral_totals(wallet)
  page = await client.trader.collateral_history_v2(user_pubkey=wallet, limit=20)
  for change in page['data']:
    print(change['timestamp'], change['category'], change['symbol'], change['amount'])
```

`amount` is in the asset's smallest unit: millionths for USDC.
