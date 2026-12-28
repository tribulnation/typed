# Deposit, Withdraw & Lend

These calls need an [API key](../api-keys.md) and use real funds. Withdrawing, lending,
borrowing and vaults have not been run live with this client yet, so start with a small amount.

## Deposit

```python
from typed_backpack import Backpack

async with Backpack.new() as client:
  address = await client.capital.deposit_address('Solana')
  print(address['address'])
  for deposit in await client.capital.deposits():
    print(
      deposit['createdAt'], deposit['symbol'], deposit['quantity'], deposit['status']
    )
```

`client.assets.list()` gives each asset's blockchains, minimums and fees.

## Withdraw

```python
from decimal import Decimal
from typed_backpack import Backpack

async with Backpack.new() as client:
  withdrawal = await client.capital.request_withdrawal(
    address='YOUR_ADDRESS',
    blockchain='Solana',
    symbol='USDC',
    quantity=Decimal('10'),
    client_id='withdrawal-1',
  )
  print(withdrawal['id'], withdrawal['status'])
```

An address without two-factor exemption also needs `two_factor_token`, a code from your
authenticator app. If the reply is lost, look for your `client_id` with
`client.capital.withdrawals(client_id='withdrawal-1')` before you send it again.

## Borrow And Lend

```python
from decimal import Decimal
from typed_backpack import Backpack

async with Backpack.new() as client:
  for market in await client.borrow_lend_markets.list():
    print(market['symbol'], market['lendInterestRate'], market['borrowInterestRate'])

  await client.borrow_lend.execute('USDC', side='Lend', quantity=Decimal('10'))
  for position in await client.borrow_lend.positions():
    print(position['symbol'], position['netQuantity'])
```

## Vaults

```python
from decimal import Decimal
from typed_backpack import Backpack

async with Backpack.new() as client:
  for vault in await client.vaults.list():
    print(vault['id'], vault['vaultToken'], vault['minMintQuantity'])

  await client.vaults.mint(1, symbol='USDC', quantity=Decimal('10'))
  await client.vaults.redeem(1)  # all the tokens, after the vault's delay
```
