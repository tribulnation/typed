# Manage Deposits & Withdrawals

These methods need an API key: see [API Keys Setup](../api-keys.md). Reading needs the Read permission, transfers need Trade, and withdrawals need Withdraw. OKX does not support deposits or withdrawals in demo trading.

## Networks And Fees

```python
from typed_okx import OKX

async with OKX.new() as client:
  for network in await client.funding.currencies('USDT'):
    print(network['chain'], network['canDep'], network['canWd'])
    print(network['minWd'], network['fee'])
```

There is one row per currency and network. `chain` is the name that the other methods use, such as `USDT-ERC20`.

## Deposit Address

```python
from typed_okx import OKX

async with OKX.new() as client:
  for address in await client.funding.deposit_address('USDT'):
    print(address['chain'], address['addr'], address.get('tag'), address.get('memo'))
```

If a currency needs a tag, memo or payment identifier, it comes in `tag`, `memo`, `pmtId` or `addrEx`. Send it with the deposit, or the funds may be lost.

## History

```python
from typed_okx import OKX

async with OKX.new() as client:
  for deposit in await client.funding.deposit_history(ccy='USDT'):
    print(deposit['ts'], deposit['chain'], deposit['amt'], deposit['state'])

  for withdrawal in await client.funding.withdrawal_history(ccy='USDT'):
    print(withdrawal['ts'], withdrawal['chain'], withdrawal['amt'], withdrawal['state'])
```

`state` is a code, explained in the field's documentation: for example, a deposit in state `2` was successful.

## Transfer Between Your Accounts

A deposit arrives in the account that `deposit_address` gives in `to`: `6` for funding or `18` for trading. Orders use the trading account, and withdrawals the funding one:

```python
from typed_okx import OKX

async with OKX.new() as client:
  await client.funding.transfer(
    {'ccy': 'USDT', 'amt': '100', 'from': '6', 'to': '18', 'clientId': 'mytransfer1'}
  )
  print(await client.funding.transfer_state(client_id='mytransfer1'))
```

The reply does not confirm the transfer, so check its state. If the call raises, also check it before repeating the transfer: [it may have gone through](../reference/error-handling.md#was-my-order-placed).

## Withdraw

```python
from typed_okx import OKX

async with OKX.new() as client:
  requested = await client.funding.withdraw(
    {
      'ccy': 'USDT',
      'amt': '100',
      'dest': '4',
      'chain': 'USDT-ERC20',
      'toAddr': 'your_verified_address',
      'clientId': 'mywithdrawal1',
    }
  )
  print(requested[0]['wdId'])
```

- Verify the address first on OKX's website or app.
- `dest` is `4` for on-chain, or `3` for another OKX account.
- `amt` does not include the fee, which must also be available.
- Withdrawals leave from the funding account.
- Some countries require the recipient's details, in `rcvrInfo`.
- If the call raises, look for your `clientId` in `withdrawal_history` before trying again: [the withdrawal may have gone through](../reference/error-handling.md#was-my-order-placed).

`cancel_withdrawal` cancels one that has not been processed yet.

## Fiat And Conversions

`client.funding.fiat` has bank deposits, withdrawals and fiat trades, and `client.funding.convert` has conversions between cryptocurrencies. If `convert.trade` raises, look for your `cl_treq_id` in `convert.history` before trying again: [the conversion may have gone through](../reference/error-handling.md#was-my-order-placed).

## Not Tested Live

Nothing that moves funds was tested: `transfer`, `withdraw`, `cancel_withdrawal`, `unlock_deposit`, `convert.trade`, `convert.estimate_quote` and, for fiat, trades, quotes and withdrawals. They follow OKX's documentation. The fields of the withdrawal history do too. **Start with a small amount.**
