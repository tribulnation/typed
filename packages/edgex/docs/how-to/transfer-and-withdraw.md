# Transfer & Withdraw

Both move funds, and both are signed with the
[wallet key](../authenticated-setup.md), not the signer key.

## Transfer To Another edgeX Account

```python
from decimal import Decimal
from uuid import uuid4
from typed_edgex import EdgeX

async with EdgeX.new() as client:
  available = await client.transfer.available(coin_id='1000')  # USDC
  print(available['availableAmount'])
  created = await client.transfer.create(
    coin_id='1000',
    amount=Decimal('10'),
    receiver_account_id='receiver_account_id',
    transfer_reason='USER_TRANSFER',
    client_transfer_id=str(uuid4()),
  )
  [transfer] = await client.transfer.transfers_out(
    transfer_out_id_list=[created['transferOutId']]
  )
  print(transfer['status'])
```

The call returns once edgeX accepts the transfer. Read its `status`:
`SUCCESS_CENSOR_SUCCESS` means edgeX accepted it but it can still be rejected, and
`SUCCESS_L2_APPROVED` is final. A status starting with `FAILED` did not go through.

### If The Reply Is Lost

Nothing is retried for you. After a `NetworkError` or a plain `ApiError`, look for the transfer by the
`client_transfer_id` you passed. edgeX has no lookup by that id, so go through the recent balance
changes:

```python
from datetime import datetime, timedelta, timezone
from typed_edgex import EdgeX

async with EdgeX.new() as client:
  client_transfer_id = 'the id you passed'
  changes = await client.account.collateral_transactions_paged(
    filter_type_list=['TRANSFER_OUT'],
    filter_start_created_time_inclusive=datetime.now(timezone.utc) - timedelta(hours=1),
  )
  if changes:
    transfers = await client.transfer.transfers_out(
      transfer_out_id_list=[change['transferOutId'] for change in changes]
    )
    found = [t for t in transfers if t['clientTransferId'] == client_transfer_id]
    print(found[0]['status'] if found else 'not found')
```

A transfer that is still being checked may not be there yet, so look more than once. Only if it is
not there, send it again with the same `client_transfer_id`: edgeX's docs say that id prevents a
repeat, but we have not tested it, and a new id could transfer twice.
Without an id of your own you cannot tell the transfer apart.

## Withdraw To A Chain

A withdrawal takes three steps: describe it, ask for its fee, and submit it with the fee taken
out of the amount. Amounts here are whole numbers in the token's smallest unit, sent as text.

```python
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4
from typed_edgex import EdgeX
from typed_edgex.schemas import WithdrawalAttempt

async with EdgeX.new() as client:
  account = await client.account.info()
  metadata = await client.meta.metadata()
  chains = {chain['chainId']: chain for chain in metadata['multiChain']['chainList']}
  usdc = next(t for t in chains['3343']['tokenList'] if t['token'] == 'USDC')
  amount = int(Decimal('25') * 10 ** usdc['decimals'])

  attempt: WithdrawalAttempt = {
    'userAddress': account['ethAddress'],
    'source': 'perpv2',
    'sourceAccount': account['id'],
    'tokenAddress': usdc['tokenAddress'],
    'amount': str(amount),
    'fee': '0',
    'destination': 'chain-3343',  # Edge Chain
    'destinationAccount': account['ethAddress'],
    'clientWithdrawId': str(uuid4()),
    'expireTime': datetime.now(timezone.utc) + timedelta(minutes=5),
  }
  quote = await client.asset.fee(attempt)
  attempt['fee'] = quote['fee']
  attempt['amount'] = str(amount - int(quote['fee']))

  withdrawal = await client.asset.submit(attempt)
  print(withdrawal['flowId'])
```

`amount` and `fee` are signed exactly as you give them, so do not skip the subtraction. Each
token in the metadata has `withdrawEnable` and `minWithdrawSize`. Check `destinationAccount`
twice: a withdrawal cannot be undone.

### If The Withdrawal's Reply Is Lost

After a `NetworkError` or a plain `ApiError`, the withdrawal may have gone through. **Do not submit it
again before you have looked for it**, or the money could leave twice:

```python
from datetime import datetime, timedelta, timezone
from typed_edgex import EdgeX

async with EdgeX.new() as client:
  changes = await client.account.collateral_transactions_paged(
    filter_type_list=['WITHDRAW'],
    filter_start_created_time_inclusive=datetime.now(timezone.utc) - timedelta(hours=1),
  )
  for change in changes:
    print(change['createdTime'], change['deltaAmount'], change['withdrawId'])
```

These rows do not carry your `clientWithdrawId`, so compare the time and the amount. A withdrawal
may take a while to show up: look more than once.

Only if it is not there, submit the same `attempt` again, with the same `clientWithdrawId`. edgeX's
docs say that id prevents a repeat, but we have not tested it, and a new id could withdraw twice.
The attempt is only good until its `expireTime`.

## Deposit

Deposits are made on a chain, from your wallet. `client.asset.deposit_data(...)` returns the
transaction to sign and send yourself. It moves nothing.

## History

```python
from typed_edgex import EdgeX

async with EdgeX.new() as client:
  changes = await client.account.collateral_transactions_paged(
    filter_type_list=['DEPOSIT', 'WITHDRAW', 'TRANSFER_IN', 'TRANSFER_OUT']
  )
  for change in changes:
    print(change['createdTime'], change['type'], change['deltaAmount'])
```

The [account stream](listen-to-live-streams.md#account-updates) reports deposits, withdrawals and
transfers as they happen.
