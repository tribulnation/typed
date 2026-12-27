# Fetch Account Data

Balances, transactions, fees and positions. Needs credentials, see
[API Keys Setup](../api-keys.md).

On a real account, the calls under Balances, Transactions and Trading Fees have been run. The calls
for perpetuals have not.

## Balances

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  balances = await client.account.balances.account_balances()
  for balance in balances:
    print(balance['currency'], balance['available'], balance['reserved'])

  usd = await client.account.balances.account_balance('usd')
  print(usd['total'])
```

`reserved` is what your open orders hold. `total` is `available` plus `reserved`.

## Transactions

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  transactions = await client.account.transactions.user_transactions(limit=100)
  for transaction in transactions:
    if transaction['type'] == '2':  # a trade
      print(transaction['id'], transaction.get('order_id'), transaction['fee'])
```

This is the history of the account: trades, deposits, withdrawals and other movements, newest
first. For one market, use `market_user_transactions('btcusd')`.

- `type` says what each one is. `0` is a deposit, `1` a withdrawal and `2` a trade.
- Each transaction also has one field per currency moved, with the amount. Read it with
  `.get('btc')`. It is negative if the currency left the account.
- `fee` is not included in the amounts. In every trade we have seen it was in the counter currency,
  USD for BTC/USD, for a buy and for a sale alike. All of them were on markets quoted in USD.
- Nothing says whether a trade was maker or taker.
- `limit` is 100 by default and at most 1,000.
- `since_timestamp` and `until_timestamp` reach 30 days back. For older transactions, see
  [Paginate Through Results](paginate-through-results.md).

## Trading Fees

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  fee = await client.account.fees.trading_fee('btcusd')
  print(fee['fees']['maker'], fee['fees']['taker'])
```

Fees are in percent: `0.15` is 0.15%. `trading_fees()` returns every market.

## Margin

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  margin = await client.derivatives.margin_info()
  print(margin['account_margin_available'], margin['account_margin_currency'])

  for setting in await client.derivatives.leverage_settings():
    print(setting['market'], setting['margin_mode'], setting.get('leverage_current'))
```

`collateral_currencies()` lists the currencies accepted as collateral.

## Positions

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  positions = await client.derivatives.open_positions()
  for position in positions:
    print(position['id'], position['market'], position['side'], position['size'])
    print(position['pnl_unrealized'], position.get('estimated_liquidation_price'))
```

`market_open_positions('btcusd-perp')` returns those of one market, and
`position_status(position_id)` returns one position, open or closed.

## Position History

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  positions = await client.derivatives.position_history(limit=100)
  for position in positions:
    print(position['market'], position['time_closed'], position['pnl'])
```

## Settlements And Funding

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  settlements = await client.derivatives.position_settlement_transactions(limit=100)
  for settlement in settlements:
    print(settlement['settlement_time'], settlement['pnl_settled'])
    print(settlement['pnl_component_funding'], settlement['pnl_component_fees'])
```

Each settlement splits its profit and loss into price changes, fees, funding and socialized
losses.

## Trades On Perpetuals

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  trades = await client.derivatives.market_trade_history(market_symbol='btcusd-perp')
  for trade in trades:
    print(trade['datetime'], trade['side'], trade['price'], trade['amount'], trade['fee'])
```

`trade_history(order_id=...)` returns the trades of one order.
