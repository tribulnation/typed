# Deposit, Withdraw & Transfer

These calls need an API key, and transfers one with the `transfer` permission. See
[Authenticated Setup](../authenticated-setup.md). Deposits and
transfers between wallets have been tested only in the sandbox. Withdrawals and transfers to a
subaccount have never been run, so start with a small amount.

An account has three wallets: `margin` backs your perps, `spot` pays for spot orders, and `main` is
the main one. Many calls name a wallet as `{'id': account_id, 'wallet': 'margin'}`.

## Deposit

```python
from typed_ondo_perps import OndoPerps

async with OndoPerps.new() as client:
  account = await client.account.get()
  address = await client.wallet.provision_address(
    network='arbitrum',
    symbol='USDC',
    deposit_destination={'id': account['accountID'], 'wallet': 'margin'},
  )
  print(address)
  for deposit in await client.wallet.deposits():
    print(deposit)
```

Send only that asset, on that network, to the address you get. USDC goes over `ethereum` or `arbitrum`,
and tokenized stocks only over `ethereum`. You send tokens and are credited shares: see
[Shares, Not Tokens](place-and-manage-orders.md#shares-not-tokens). Deposits and withdrawals work on the main account only:
a subaccount gets its funds by transfer.

## Withdraw

An address must be in your address book first. Add it in the Ondo Perps app, or with a
[wallet login](../authenticated-setup.md#wallet-login): sign the message of
`client.auth.address_book_challenge`, and send it with `client.auth.complete_address_book`. A new
address can have a waiting time: see `cooldownEnds` in `client.wallet.address_book()`.

```python
from decimal import Decimal
from uuid import uuid4
from typed_ondo_perps import OndoPerps

withdrawal_id = str(uuid4())  # keep it, to find the withdrawal again

async with OndoPerps.new() as client:
  account = await client.account.get()
  print(await client.wallet.withdrawal_limits())
  withdrawal = await client.wallet.withdraw(
    customer_withdrawal_id=withdrawal_id,
    symbol='USDC',
    network='arbitrum',
    amount=Decimal('25'),
    address='YOUR_WALLET_ADDRESS',
    from_={'id': account['accountID'], 'wallet': 'margin'},
  )
  print(withdrawal['withdrawal_status'])
```

A withdrawal cannot be recalled. If the reply is lost, look in `client.wallet.withdrawals()` before you
send another one. `client.streams.private.withdrawals()` reports its progress live.

## Move Funds Between Wallets

```python
from decimal import Decimal
from typed_ondo_perps import OndoPerps

async with OndoPerps.new() as client:
  account = await client.account.get()
  await client.spot.balances.transfer(
    from_={'id': account['accountID'], 'wallet': 'margin'},
    to={'id': account['accountID'], 'wallet': 'spot'},
    symbol='USDC',
    amount=Decimal('100'),
  )
  for transfer in await client.spot.balances.transfers_paged():
    print(transfer['time'], transfer['symbol'], transfer['amount'])
```

Funds move between `spot` and either `margin` or `main`. What leaves the `margin` wallet no longer
backs your positions. Transfers have no id of your own to look them up by: after an unclear error,
check the balances before you repeat one.

`client.account.subaccount_transfer` takes the same fields, with the ids of two of your accounts. It
needs a key of the main account. Subaccounts are created in the Ondo Perps app.
