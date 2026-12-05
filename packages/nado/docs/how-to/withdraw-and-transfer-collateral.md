# Withdraw & Transfer Collateral

Deposits are on-chain transactions on Ink (made in the Nado app or against the Nado
contracts), not API calls. Withdrawals and transfers between subaccounts are signed
executes, available on `client.gateway`.

## Check What You Can Withdraw

```python
from typed_nado import Nado

async with Nado.new() as client:
  limit = await client.gateway.max_withdrawable(product_id=0)  # 0 is USDT0
  print(limit['max_withdrawable'] / 10**18)

  fees = await client.gateway.fee_rates()
  print(fees['withdraw_sequencer_fees'][0] / 10**18)  # flat USDT0 withdrawal fee
```

Pass `spot_leverage=False` to see the limit without borrowing. Both values are x18.

## Withdraw

Withdrawal amounts use the token's native decimals, not x18: USDT0 has 6, so 25 USDT0 is
`25 * 10**6`.

> **Real funds:** this signs and executes on mainnet with real funds; try `Nado.new(network='testnet')` first.

```python
from typed_nado import Nado

async with Nado.new() as client:
  await client.gateway.withdraw_collateral({'productId': 0, 'amount': 25 * 10**6})
```

The funds go to the wallet that owns the subaccount, minus the flat fee.
`withdraw_collateral_v2` pays a dynamic fee instead (quote it with `dynamic_fee_quote`, cap
it with `max_fee_x18`) and can send to any address via `sendTo`; a non-zero `sendTo` must be
signed by the owner key, not a linked signer. Withdrawals appear in
`client.archive.events(..., event_types=['withdraw_collateral'])`.

## Sign Now, Send Later

To record a withdrawal before it goes out (so that after a crash you can tell whether it
executed, and never sign a second one for the same intent), sign it alone, persist it, then
send it. Signing makes no network call, so it needs the owner wallet's next `tx_nonce`:

> **Real funds:** sending executes on mainnet with real funds; try `Nado.new(network='testnet')` first.

```python
import dataclasses
import json

from typed_nado import Nado
from typed_nado.core import SignedWithdrawal

async with Nado.new() as client:
  assert client.credentials  # a signing client
  nonces = await client.gateway.nonces(client.credentials.owner)
  signed = client.gateway.sign_withdraw_collateral(
    {'productId': 0, 'amount': 25 * 10**6, 'nonce': nonces['tx_nonce']}
  )
  stored = json.dumps(dataclasses.asdict(signed))  # persist this first

  await client.gateway.send_signed(SignedWithdrawal(**json.loads(stored)))
```

`sign_withdraw_collateral_v2` does the same for `withdraw_collateral_v2`. The stored
`payload` is the exact JSON sent; `send_signed` changes nothing in it. The signature holds no
deadline, so a stored withdrawal stays valid until its nonce is used.

The venue accepts each `tx_nonce` of a wallet once, in order, so `signed.nonce` names the
withdrawal. To reconcile, read `client.gateway.nonces(...)['tx_nonce']`: while it still
equals `signed.nonce`, nothing used that nonce and sending the same `signed` again is safe;
once it is higher, the nonce is spent, and the subaccount's `withdraw_collateral` events in
the archive show whether this withdrawal spent it. `signed.digest` is the EIP-712 hash of what
was signed, for your own records; the venue does not look withdrawals up by it. Sign with a
nonce no other execute of the wallet is about to use: one-call withdrawals and transfers on
the same wallet fetch and consume the next `tx_nonce` too.

## Transfer Between Subaccounts

> **Real funds:** this signs and executes on mainnet with real funds; try `Nado.new(network='testnet')` first.

```python
from typed_nado import Nado
from typed_nado.core import subaccount_bytes32

async with Nado.new() as client:
  other = subaccount_bytes32('0xYourWalletAddress', 'savings')
  await client.gateway.transfer_quote({'recipient': other, 'amount': 10 * 10**18})
```

Transfers move USDT0 in x18 units (at least 5 USDT0), are charged a flat fee, and a wallet
can send to at most 5 new recipients per 24 hours.

## Deposit Address

Each subaccount has a direct-deposit address: tokens sent there are credited to it.

```python
from typed_nado import Nado

async with Nado.new() as client:
  address = await client.archive.direct_deposit_address()
  print(address['v1_address'])
```
