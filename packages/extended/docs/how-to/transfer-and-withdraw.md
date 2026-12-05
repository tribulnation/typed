# Transfer & Withdraw

Transfers and withdrawals are signed with your Stark key, so they need a
[signing client](../authenticated-setup.md). Deposits are made on-chain, from the Extended web
app; their history shows up in asset operations below.

## Transfer Between Sub-Accounts

```python
from decimal import Decimal
from typed_extended import Extended

async with Extended.new() as client:
  me = await client.account.info()
  subs = await client.account.sub_accounts()
  target = next(sub for sub in subs if sub['accountId'] != me['accountId'])
  result = await client.funds.transfer(
    from_account=me['accountId'],
    to_account=target['accountId'],
    amount=Decimal('10'),
    transferred_asset='USD',
  )
  print(result['id'], result['validSignature'])
```

Both sub-accounts must belong to the same wallet, and the client must hold the sending
sub-account's API key, Stark key and vault: to move funds back, build a client with the other
sub-account's credentials. The client looks up the receiving vault and key itself.

## Withdraw To Starknet

Starknet-wallet accounts can withdraw straight to a Starknet address:

```python
from decimal import Decimal
from typed_extended import Extended

async with Extended.new() as client:
  withdrawal_id = await client.funds.withdraw(
    {
      'chainId': 'STRK',
      'amount': Decimal('25'),
      'asset': 'USD',
      'recipient': '0x0123...',
    }
  )
```

## Withdraw To An EVM Chain

EVM-wallet accounts withdraw through the bridge: list the supported chains, request a quote,
commit it, then withdraw with its id.

```python
from decimal import Decimal
from typed_extended import Extended

async with Extended.new() as client:
  config = await client.funds.bridge_config()
  print([chain['chain'] for chain in config['chains']])  # ARB, ETH, BASE, ...
  quote = await client.funds.bridge_quote(
    chain_in='STRK', chain_out='ARB', amount=Decimal('25')
  )
  print(quote['fee'])
  await client.funds.commit_quote(quote['id'])
  withdrawal_id = await client.funds.withdraw(
    {
      'chainId': 'ARB',
      'amount': Decimal('25'),
      'asset': 'USD',
      'quoteId': quote['id'],
    }
  )
```

`asset` is the collateral asset `USD` or an active tradable spot asset. A `STRK` withdrawal
needs `recipient`; a bridge withdrawal needs `quoteId` and signs to the account's bridge
address unless you pass `recipient`.

## Sign Now, Send Later

`withdraw` signs and sends in one call. To keep a record of the exact request before it
leaves, for example so that after a restart you can check whether it went through instead
of signing a new one, split it in two: `sign_withdraw` takes the same withdrawal and returns
a `SignedWithdrawal` without sending anything, and `send_signed` sends that body unchanged.

```python
import dataclasses
import json
from decimal import Decimal
from typed_extended import Extended, SignedWithdrawal

async with Extended.new() as client:
  signed = await client.funds.sign_withdraw(
    {
      'chainId': 'STRK',
      'amount': Decimal('25'),
      'asset': 'USD',
      'recipient': '0x0123...',
    }
  )
  stored = json.dumps(dataclasses.asdict(signed))  # persist this first
  print(signed.nonce, signed.msg_hash, signed.expiration)

  # later, possibly after a restart
  withdrawal_id = await client.funds.send_signed(SignedWithdrawal(**json.loads(stored)))
```

Signing reads the asset and, when needed, the account (both cached), but sends no
withdrawal. The stored object holds no API key: `send_signed` adds it, so a client with only
the API key can send it. It can only be sent on the network it was signed for, and its
signature expires after 15 days (`expiration`, epoch seconds).

Extended assigns the withdrawal id only when it accepts the withdrawal, and its history
does not show the nonce or hash. To check whether a stored withdrawal went through, look in
`client.account.asset_operations(type=['WITHDRAWAL'])` for one from `signed.account_id`
with the same amount and chain, after it was signed. Sending the same `SignedWithdrawal`
again repeats the same signed settlement; it never creates a different withdrawal.

## Deposit, Withdrawal And Transfer History

```python
from typed_extended import Extended

async with Extended.new() as client:
  operations = await client.account.asset_operations_paged(
    type=['DEPOSIT', 'WITHDRAWAL', 'TRANSFER']
  )
  for operation in operations:
    print(
      operation['time'],
      operation['type'],
      operation['status'],
      operation['amount'],
      operation['fee'],
    )
```
