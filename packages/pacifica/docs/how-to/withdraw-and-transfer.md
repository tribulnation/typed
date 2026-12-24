# Withdraw & Transfer

These calls move funds and are signed. See [Authenticated Setup](../authenticated-setup.md). Withdrawals
and spot transfers have not yet been run live with this client, and USDC transfers only on testnet,
so start with a small amount.

Deposits are made on chain, from the Pacifica app, and are not part of the API. This page covers
what comes after.

## Withdraw USDC

```python
from decimal import Decimal
from uuid import uuid4
from typed_pacifica import Pacifica

idempotency_key = str(uuid4())  # keep it: a retry must send the same key

async with Pacifica.new() as client:
  receipt = await client.account.withdraw({
    'amount': Decimal('25'),
    'idempotency_key': idempotency_key,
  })
  print(receipt['batch_nonce'], receipt['fee_amount'])
```

The money goes to the account's own address: on Solana for a Solana account, on Arbitrum for an EVM
one. An EVM account must also pass `'destination_chain': 'arbitrum'`. The amount must be above 1
USDC, and a 1 USDC fee comes out of it.

Always set `idempotency_key`, and keep it until the withdrawal is done. If the reply is lost, send
the same request with the same key: Pacifica returns the first result instead of withdrawing twice.

With two-factor authentication on, add a code from your authenticator app:

```python
from decimal import Decimal
from uuid import uuid4
from typed_pacifica import Pacifica

idempotency_key = str(uuid4())

async with Pacifica.new() as client:
  await client.account.withdraw({
    'amount': Decimal('25'),
    'idempotency_key': idempotency_key,
    'two_factor': {'type': 'totp', 'code': '123456'},
  })
```

## Withdraw Spot Assets

Only Solana accounts can withdraw spot assets. The fee depends on the asset:

```python
from decimal import Decimal
from uuid import uuid4
from typed_pacifica import Pacifica

idempotency_key = str(uuid4())

async with Pacifica.new() as client:
  bridge = await client.spot.bridge_info()
  print(bridge)
  await client.account.withdraw_spot({
    'symbol': 'SOL',
    'amount': Decimal('0.5'),
    'idempotency_key': idempotency_key,
  })
```

## Follow Deposits And Withdrawals

```python
from typed_pacifica import Pacifica

async with Pacifica.new() as client:
  for withdrawal in await client.account.pending_withdrawals():
    print(withdrawal['created_at'], withdrawal['amount'])
  for withdrawal in await client.account.withdrawal_history_paged():
    print(withdrawal['created_at'], withdrawal['amount'], withdrawal['transaction_id'])
  for deposit in await client.account.deposit_history_paged():
    print(deposit['created_at'], deposit['amount'], deposit['transaction_id'])
```

`client.streams.account_transfers()` reports the same events live.

## Subaccounts

```python
from decimal import Decimal
from uuid import uuid4
from typed_pacifica import Pacifica

idempotency_key = str(uuid4())

async with Pacifica.new() as client:
  listed = await client.subaccounts.list()
  for subaccount in listed['subaccounts']:
    print(subaccount['address'], subaccount['balance'])

  result = await client.subaccounts.transfer_funds(
    to_account='SUBACCOUNT_ADDRESS',
    amount=Decimal('100'),
    idempotency_key=idempotency_key,
  )
  if not result['success']:
    print('not transferred:', result['error'])
```

Check `success`: Pacifica can answer that a transfer was not made without the call raising.

A transfer goes from the client's account to one of its subaccounts, or back to its main account.
`transfer_spot` does the same for a spot asset. Sending a transfer again with the same
`idempotency_key` is refused, so a retry cannot run twice.

To add a subaccount, call `client.subaccounts.create` with the new account's private key. That key
signs on your machine and is never sent. The client itself must use the main account's own key, not
an agent key.
