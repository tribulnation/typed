# Manage Deposits & Withdrawals

Except for the networks, these methods need an API key with permission for the wallet, and for withdrawals to withdraw: see [API Keys Setup](../api-keys.md).

## Networks

```python
from typed_gate import Gate

async with Gate.new(public=True) as client:
  for network in await client.wallet.currency_chains('USDT'):
    print(network['chain'], network['is_deposit_disabled'], network['is_withdraw_disabled'])
```

`chain` is the name that the other methods use. Fees and limits are in `client.wallet.withdraw_status()`, which needs a key.

## Deposit Address

```python
from typed_gate import Gate

async with Gate.new() as client:
  print(await client.wallet.deposit_address('USDT'))
```

If a network needs a memo or tag, send it with the deposit, or the funds may be lost.

## History

```python
from typed_gate import Gate

async with Gate.new() as client:
  print(await client.wallet.deposits_paged(currency='USDT'))
  print(await client.wallet.withdrawals_paged(currency='USDT'))
```

Without `from_`, Gate returns the last 7 days. One request covers at most 30.

## Transfer Between Your Accounts

```python
from typed_gate import Gate

async with Gate.new() as client:
  transfer = await client.wallet.transfer(
    currency='USDT', from_='spot', to='futures', amount='100', settle='usdt'
  )
  print(transfer)
```

## Withdraw

```python
from typed_gate import Gate

async with Gate.new() as client:
  withdrawal = await client.wallet.withdrawal.withdraw(
    amount='100',
    currency='USDT',
    chain='ETH',
    address='your_address',
    withdraw_order_id='mywithdrawal1',
  )
  print(withdrawal)
```

**If the destination needs a memo or tag, pass it as `memo`**, or the funds can be lost. `is_tag` in `currency_chains` tells which networks use one.

If the call raises, look for your `withdraw_order_id` in `client.wallet.withdrawals` before trying again: [the withdrawal may have gone through](../reference/error-handling.md#was-my-order-placed).

## Not Tested Live

Only `currency_chains` ran against Gate. **Transfers, withdrawals and everything else on this page have never run on a real or test account**, only against a simulated Gate server. They follow Gate's documentation. Start with a small amount.
