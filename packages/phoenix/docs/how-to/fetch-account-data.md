# Fetch Account Data

Accounts on Phoenix are public: these calls take any wallet's address and need no key.

To try them without an account of your own, use the address of someone who trades. Fills do not name
the trader, but a Solana explorer shows who signed the `transactionSignature` of a
[recent fill](fetch-market-data.md#recent-fills): usually the trader's wallet.

## Balances, Positions and Open Orders

```python
from typed_phoenix import Phoenix

wallet = '...'  # any wallet's address

async with Phoenix.new(public=True) as client:
  state = await client.trader.state(wallet)
  for account in state['snapshot']['subaccounts']:
    margin = account.get('margin')
    if margin:
      print(account['subaccountIndex'], margin['portfolioValue']['ui'], margin['riskTier'])
    for position in account.get('positions', []):
      print(position['symbol'], position['basePositionLots'], position['entryPriceUsd'])
    for market in account.get('orders', []):
      for order in market['orders']:
        print(market['symbol'], order['side'], order['priceUsd'], order['orderSequenceNumber'])
```

Subaccount `0` is the cross-margin account; the others are isolated. A wallet without an account
gets an empty state, not an error. `basePositionLots` and `collateral` are whole numbers of small
units: see [Numbers & Units](../reference/numbers.md).

## Margin From the Chain

The API can be a moment behind the chain. `contract.views` asks Phoenix's program through your
node, for the client's own wallet:

```python
from typed_phoenix import Phoenix

async with Phoenix.new() as client:
  exchange = await client.exchange.get()
  margin = await client.contract.views.margin(exchange)
  print(margin.effective_collateral, margin.withdrawable, margin.risk_tier)

  position = await client.contract.views.margin_for_asset(exchange, 'SOL')
  print(position.size, position.entry_price, position.unrealized_pnl)

  liquidation = await client.contract.views.liquidation_price(exchange, 'SOL')
  print(liquidation.status, liquidation.price)
```

These are in USDC and units of the asset. `size` is negative when short.

## History

```python
from typed_phoenix import Phoenix

wallet = '...'

async with Phoenix.new(public=True) as client:
  fills = await client.trader.trades_v2(user_pubkey=wallet, trader_pda_index=0, limit=50)
  for fill in fills['data']:
    print(fill['timestamp'], fill['marketSymbol'], fill['baseLotsDelta'], fill['price'], fill['fees'])

  orders = await client.trader.orders_v2(user_pubkey=wallet, limit=50)
  funding = await client.trader.funding_history(authority=wallet, limit=50)
  collateral = await client.trader.collateral_history_v2(user_pubkey=wallet, limit=50)
  liquidations = await client.trader.liquidation_history(user_pubkey=wallet)
```

`orders_v2` has orders that filled or rested, not those still in the book, which are in `state`.
Each call returns one page: see [Paginate Through Results](paginate-through-results.md).

## Positions, Open and Closed

```python
from typed_phoenix import Phoenix

wallet = '...'

async with Phoenix.new(public=True) as client:
  page = await client.trader.positions.list(
    user_pubkey=wallet, trader_pda_index=0, status='closed', limit=20
  )
  for position in page['data']:
    print(position['marketSymbol'], position['side'], position['netPnl'], position['closeReason'])
```

`positions.trades`, `positions.events` and `positions.series` follow one position by its
`positionId`.

## Profit Over Time

```python
from typed_phoenix import Phoenix

wallet = '...'

async with Phoenix.new(public=True) as client:
  for point in await client.trader.pnl(wallet, resolution='1d', limit=30):
    print(point['endTime'], point['cumulativePnl'], point['unrealizedPnl'])
```

## Which Method to Call

Several calls exist in three forms, by what they take:

| Name | Takes | Covers |
| - | - | - |
| `trades_v2`, `pnl`, `collateral_history_v2` | `user_pubkey`: the wallet | All its accounts |
| `cross_collateral_history_v2` | `authority`: the wallet | Only its cross-margin account |
| `account_trades_v2`, `account_pnl`, `account` | `trader_pubkey` or `pubkey`: the account's own address on the chain | That account |

`trader_pda_index` is `0` unless the wallet opened more than one Phoenix account.
