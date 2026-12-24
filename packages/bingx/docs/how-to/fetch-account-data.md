# Fetch Account Data

These calls need an API key with permission to read. See [API Keys Setup](../api-keys.md).

They were called on a real account. Many had nothing to return there, so those rows follow BingX's
documentation. If one raises `ValidationError`, pass `validate=False` to get the reply as BingX sent it.

## Balances

Each product has its own account:

```python
from typed_bingx import BingX

async with BingX.new() as client:
  for account in await client.wallet.asset_overview():
    print(account['accountType'], account['usdtBalance'])  # total value of each account

  for balance in await client.swap.account.balance():
    print(balance['asset'], balance['equity'], balance['availableMargin'])

  spot = await client.wallet.spot_balance()
  for coin in spot['balances']:
    print(coin['asset'], coin['free'], coin['locked'])
```

There are also `client.wallet.fund_balance`, `client.cswap.trade.balance` and
`client.standard.balance`.

## Positions

```python
from typed_bingx import BingX

async with BingX.new() as client:
  for position in await client.swap.account.positions():
    print(position['symbol'], position['positionSide'], position['positionAmt'])
    print(position['avgPrice'], position['unrealizedProfit'])
```

`positionAmt` is positive for both directions: `positionSide` says which one it is. For the other
products, use `client.cswap.trade.positions` and `client.standard.positions`.

## Fills

```python
from datetime import datetime, timedelta, timezone

from typed_bingx import BingX

async with BingX.new() as client:
  now = datetime.now(timezone.utc)
  page = await client.swap.trade.fills(
    'BTC-USDT', start_ts=now - timedelta(days=1), end_ts=now
  )
  for fill in page['fill_history_orders']:
    print(fill['filledTime'], fill['side'], fill['qty'], fill['price'], fill['commission'])

  spot = await client.spot.trade.fills('BTC-USDT', start_time=now - timedelta(days=1))
  for fill in spot['fills']:
    print(fill['time'], fill['qty'], fill['price'], fill['commission'])
```

- `commission` is negative when you paid it.
- Both only have the last 7 days. BingX leaves out older fills without an error.
  `client.swap.trade.filled_orders` covers 30 days.
- For a USDC contract, pass `currency='USDC'` too.

## Income

Funding, fees, realized profit and transfers of USDT-M perpetuals:

```python
from typed_bingx import BingX

async with BingX.new() as client:
  income = await client.swap.account.income(income_type='FUNDING_FEE', limit=1000)
  for item in income or []:
    print(item['time'], item['symbol'], item['income'], item['asset'])
```

It only has USDT unless you pass `currency='USDC'`, and covers the last 7 days unless you pass
`start_time` and `end_time`. BingX keeps 3 months. If
there are more than `limit` records, it leaves out the rest: ask for shorter ranges.

## Fees And Leverage

```python
from typed_bingx import BingX

async with BingX.new() as client:
  fees = await client.swap.account.commission_rate('BTC-USDT')
  print(fees['commission']['makerCommissionRate'], fees['commission']['takerCommissionRate'])

  leverage = await client.swap.trade.leverage('BTC-USDT')
  print(leverage['longLeverage'], leverage['shortLeverage'])
```
