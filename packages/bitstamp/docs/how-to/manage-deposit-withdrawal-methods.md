# Manage Deposit & Withdrawal Methods

Needs credentials, see [API Keys Setup](../api-keys.md). Withdrawals also need an API key with
that permission.

Except for `currencies`, the calls on this page have never been run on a real account.

## Networks

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new(public=True) as client:
  for currency in await client.market.currencies():
    if currency['currency'] == 'USDC':
      for network in currency.get('networks', []):
        print(network['network'], network.get('deposit'), network.get('withdrawal'))
```

This call is public. `deposit` and `withdrawal` are `Enabled` or `Disabled`.

## Get A Deposit Address

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  deposit = await client.wallet.deposits.crypto_deposit_address(
    currency='usdc',
    network='ethereum',
  )
  print(deposit['address'])
  print(deposit.get('memo_id'), deposit.get('destination_tag'), deposit.get('transfer_id'))
```

Always give `network` for a currency that has several. If the reply has a `memo_id`, a
`destination_tag` or a `transfer_id`, the deposit must carry it.

## Follow Your Deposits

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  deposits = await client.account.transactions.crypto_deposits(status='PENDING')
  for deposit in deposits:
    print(deposit['id'], deposit['currency'], deposit['amount'], deposit.get('pending_reason'))
```

A `PENDING` deposit is not credited yet. If `pending_reason` is
`ADDITIONAL_INFORMATION_MISSING`, send the details of the sender with
`client.account.transactions.update_crypto_deposit`.

## Withdrawal Fees

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  fee = await client.account.fees.withdrawal_fee(currency='usdc', network='ethereum')
  print(fee['fee'])
```

`withdrawal_fees()` returns every currency and network.

## Withdraw Crypto

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  withdrawal = await client.wallet.withdrawals.crypto_withdrawal(
    currency='usdc',
    network='ethereum',
    amount='25',
    address='your_address',
  )
  print(withdrawal['id'])
```

- Some networks need a `memo_id`, a `destination_tag` or a `transfer_id` as well.
- Bitstamp may ask you to verify the address first. The methods for it are in
  `client.travel_rule`.
- If the address belongs to someone else, set `beneficiary_thirdparty=True` and name them with
  `beneficiary_id` or `beneficiary_info`.

**Never repeat a withdrawal without checking.** After a `NetworkError`, a `ValidationError` or
an `ApiError` other than `BadRequest`, `AuthError` or `RateLimited`, it may have been
requested. Bitstamp takes no ID of yours, so a repeated request is a second withdrawal. Look
for it in the list below first.

For a bank account, use `client.wallet.withdrawals.fiat_withdrawal`.

## List And Cancel Withdrawals

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  withdrawals = await client.wallet.withdrawals.withdrawal_requests(timedelta=86400)
  for withdrawal in withdrawals:
    print(withdrawal['id'], withdrawal['currency'], withdrawal['amount'], withdrawal['status'])
    if withdrawal['status'] == 0:
      await client.wallet.withdrawals.cancel_withdrawal(withdrawal['id'])
```

This example cancels every withdrawal of the last day that is still open. `timedelta` is in
seconds. `status` is `0` open, `1` in process, `2` finished, `3` canceled, `4` failed or `11`
reversed. Only an open one can be canceled.

## Move Funds Between Accounts

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  transfer = await client.wallet.transfers.transfer_from_main(
    '25',
    currency='USDC',
    sub_account=123456,
  )
  print(transfer['status'])
```

`transfer_to_main` moves them back. A repeated request is a second transfer, so check
`client.account.transactions.user_transactions` after an uncertain error. Transfers have type
`14` there.
