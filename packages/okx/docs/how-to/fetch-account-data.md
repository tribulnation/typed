# Fetch Account Data

These methods need an API key with the Read permission: see [API Keys Setup](../api-keys.md). The examples use the default site, so add `site=...` if your account is on another one.

## Balances

OKX keeps funds in two accounts: the trading account and the funding account.

```python
from typed_okx import OKX

async with OKX.new() as client:
  trading = (await client.account.balance())[0]
  print(trading['totalEq'])
  for balance in trading['details']:
    print(balance['ccy'], balance['cashBal'])

  for balance in await client.funding.balances():
    print(balance['ccy'], balance['bal'], balance['availBal'])
```

`totalEq` is in USD.

## Positions

```python
from typed_okx import OKX

async with OKX.new() as client:
  for position in await client.account.positions('SWAP'):
    print(position['instId'], position['posSide'], position['pos'], position['avgPx'])
    if (price := position.get('liqPx', '')) != '':
      print('liquidation at', price)
```

The size is in contracts for derivatives. In net mode, a negative one is short. Closed positions are in `client.account.positions_history`.

## Fills

```python
from typed_okx import OKX

async with OKX.new() as client:
  for fill in await client.trade.fills('SPOT'):
    print(fill['fillTime'], fill['side'], fill['fillPx'], fill['fillSz'])
    print('fee', fill['fee'], fill['feeCcy'])
```

`fills` covers the last 3 days, and `fills_history` the last 3 months. Each call returns at most 100 rows: for all of them, use [the `_paged` methods](paginate-through-results.md). A negative `fee` was charged, and a positive one is a rebate.

## Order History

```python
from typed_okx import OKX

async with OKX.new() as client:
  week = await client.trade.orders_history_paged('SPOT')
  quarter = await client.trade.orders_history_archive_paged('SPOT')
  print(len(week), len(quarter))
```

`orders_history` covers the last 7 days and `orders_history_archive` the last 3 months. OKX says that it keeps orders canceled without any fill for 2 hours only, and the archive leaves them out.

## Bills

A bill is any event that changes a balance: trades, fees, funding payments, transfers.

```python
from typed_okx import OKX

async with OKX.new() as client:
  for bill in await client.account.bills():
    print(bill['ts'], bill['type'], bill['ccy'], bill['balChg'])

  for bill in await client.funding.bills():
    print(bill['ts'], bill['type'], bill['ccy'], bill['balChg'])
```

- Trading account: `account.bills` covers the last 7 days and `account.bills_archive` the last 3 months. `account.bill_types` explains the codes.
- Trading account, older: `account.request_bills_history` asks OKX for a file with one quarter, back to 2021. It takes about 2 hours, and then `account.bills_history` returns its link.
- Funding account: `funding.bills` covers the last month, and `funding.bills_history` goes back to February 2021.

## Fees And Settings

```python
from typed_okx import OKX

async with OKX.new() as client:
  print(await client.account.config())
  print(await client.account.trade_fee('SPOT', inst_id='BTC-USDT'))
```

## Not Tested Live

- The fields of positions (except of X-Perps), loans and accrued interest, which follow OKX's documentation.
- Methods that change a setting, such as `set_leverage`, `set_position_mode` and `set_account_level`.
- Requesting a file of old bills, and downloading it.

[Sites & Coverage](../reference/sites-and-coverage.md) has the complete list.
