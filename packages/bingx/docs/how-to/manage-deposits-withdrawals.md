# Manage Deposits & Withdrawals

`client.wallet` needs an API key. See [API Keys Setup](../api-keys.md). It has no demo trading.

The reads were called on a real account, and one transfer was sent. No withdrawal has been.
**Try a small amount first.**

## Networks, Fees And Limits

```python
from typed_bingx import BingX

async with BingX.new() as client:
  for coin in await client.wallet.coins('USDT'):
    for network in coin['networkList']:
      print(network['network'], network['depositEnable'], network['withdrawEnable'])
      print(network['withdrawFee'], network['withdrawMin'], network['needTagOrMemo'])
```

## Deposit Addresses

```python
from typed_bingx import BingX

async with BingX.new() as client:
  page = await client.wallet.deposit_addresses('USDT')
  for address in page['data']:
    print(address['network'], address['address'], address.get('tag'))
```

If an address has a `tag`, the deposit needs it too.

## Withdraw

`client.wallet.withdraw` sends a coin to an address, which must already be in the withdrawal
address book of your account. It takes:

- `coin` and `amount`
- `address`, and `address_tag` if the network has `needTagOrMemo`
- `network`, as `coins` names it. Without it, BingX uses the default one
- `wallet_type`, the account to take it from: `1` fund, `2` standard futures, `3` perpetuals or
  `15` spot. If the fund account has too little, BingX takes the rest from spot
- `withdraw_order_id`, your own identifier, of letters and digits. Always set it, to find the
  withdrawal if the call fails

**After an error, the coin may have been sent.** Look for it with
`withdrawal_history` and its `withdraw_order_id` before you try again. See [Error Handling](../reference/error-handling.md#when-an-order-may-have-been-placed).

## Move Funds Between Your Accounts

First check what can be moved. The accounts are `fund`, `spot`, `stdFutures`, `coinMPerp` and
`USDTMPerp`:

```python
from typed_bingx import BingX

async with BingX.new() as client:
  result = await client.wallet.transferable_coins(from_account='spot', to_account='USDTMPerp')
  for coin in result['coins']:
    print(coin['asset'], coin['availableTransferAmount'])
```

Then call `client.wallet.transfer` with the same accounts, an `asset` and an `amount`. It can
succeed with a failed transfer: check that `transferErrorMsg` is empty or missing. After an error, look
for it in `transfer_history` before you try again.

## History

```python
from typed_bingx import BingX

async with BingX.new() as client:
  for deposit in await client.wallet.deposit_history(coin='USDT'):
    print(deposit['insertTime'], deposit['amount'], deposit['status'])

  for withdrawal in await client.wallet.withdrawal_history(coin='USDT'):
    print(withdrawal['applyTime'], withdrawal['amount'], withdrawal['info'])

  transfers = await client.wallet.transfer_history_paged(
    from_account='spot', to_account='USDTMPerp'
  )
  print(len(transfers))
```

A range covers at most 90 days for deposits and withdrawals.
