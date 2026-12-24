# Fetch Account Data

Pacifica accounts are public, so these reads need only an address and no key. They use the
client's own account unless you pass `account`. The examples read `PACIFICA_ACCOUNT`; see
[Authenticated Setup](../authenticated-setup.md).

## Balance And Margin

```python
from typed_pacifica import Pacifica

async with Pacifica.new() as client:
  info = await client.account.info()
  print(info['balance'], info['account_equity'], info['available_to_spend'])
  print(info['maker_fee'], info['taker_fee'])
  for asset in info['spot_balances']:
    print(asset['symbol'], asset['amount'])
```

To read some other account, pass its address. This works on a public client too:

```python
from typed_pacifica import Pacifica

async with Pacifica.new(public=True) as client:
  info = await client.account.info('ACCOUNT_ADDRESS')
```

## Positions

```python
from typed_pacifica import Pacifica

async with Pacifica.new() as client:
  positions = await client.account.positions()
  for position in positions['data']:
    print(position['symbol'], position['side'], position['amount'], position['entry_price'])
    print(position['liquidation_price'], position['realized_pnl'])
```

`amount` is always positive. `side` is `bid` for a long and `ask` for a short.

## Orders

```python
from typed_pacifica import Pacifica

async with Pacifica.new() as client:
  open_orders = await client.orders.open()
  for order in open_orders['data']:
    print(order['order_id'], order['symbol'], order['side'], order['price'])

  history = await client.orders.history(limit=50)
  for order in history['data']:
    print(order['order_id'], order['order_status'], order['average_filled_price'])
```

## Trades, Funding And Balance Changes

```python
from typed_pacifica import Pacifica

async with Pacifica.new() as client:
  trades = await client.account.trade_history(symbol='BTC', limit=50)
  for trade in trades['data']:
    print(trade['created_at'], trade['side'], trade['price'], trade['amount'], trade['fee'])

  funding = await client.account.funding_history(limit=50)
  for payment in funding['data']:
    print(payment['created_at'], payment['symbol'], payment['payout'])

  changes = await client.account.balance_history(limit=50)
  for change in changes['data']:
    print(change['created_at'], change['event_type'], change['amount'])
```

Each call returns one page. To read every page, see
[Paginate Through Results](paginate-through-results.md).

## Equity Over Time

```python
from typed_pacifica import Pacifica

async with Pacifica.new() as client:
  for point in await client.account.equity_history(time_range='7d'):
    print(point['timestamp'], point['account_equity'], point['pnl'])
```

## Reads That Need A Key

A few lists are private and signed: `client.subaccounts.list()`, `client.agent_keys.list()`,
`client.api_config_keys.list()` and `client.two_factor.status()`. Without a key they raise
`AuthError`.
