# Run Bots & Copy Traders

`client.trading_bot` runs OKX's trading bots, and `client.copy_trading` copies other traders or leads your own copiers. Both need [an API key](../api-keys.md), with the Trade permission to change anything, except for the public data below.

OKX only documents them for the Global site.

| Section | Bot |
|---|---|
| `trading_bot.grid` | Buys low and sells high within a price range, with spot or contracts |
| `trading_bot.dca` | Buys more as the price moves against it (Martingale) |
| `trading_bot.signal` | Trades contracts on signals from TradingView or your own |
| `trading_bot.recurring` | Buys a fixed amount every hour, day, week or month |

## Choose A Grid

```python
from typed_okx import OKX

async with OKX.new(public=True) as client:
  suggested = (await client.trading_bot.grid.ai_param('grid', inst_id='BTC-USDT'))[0]
  print(suggested['minPx'], suggested['maxPx'], suggested['gridNum'])
  print(suggested['minInvestment'], suggested['ccy'])
```

## Start And Stop A Bot

```python
from typed_okx import OKX

async with OKX.new() as client:
  placed = await client.trading_bot.grid.place_order(
    {
      'instId': 'BTC-USDT',
      'algoOrdType': 'grid',
      'minPx': '40000',
      'maxPx': '60000',
      'gridNum': '20',
      'quoteSz': '500',
    }
  )
  bot_id = placed[0]['algoId']

  for bot in await client.trading_bot.grid.orders_pending('grid'):
    print(bot['algoId'], bot['state'], bot['totalPnl'])

  await client.trading_bot.grid.stop_orders(
    [{'algoId': bot_id, 'instId': 'BTC-USDT', 'algoOrdType': 'grid', 'stopType': '2'}]
  )
```

With `stopType` `1` a spot grid sells what it bought, and with `2` it keeps it. Contract grids are `contract_grid`, and need a `direction` and a `lever`.

The other bots have the same methods: `place_order`, `orders_pending`, `orders_history`, `sub_orders` for the orders that the bot placed, and `stop_orders`, or `stop_order` for DCA. If you stop several and only some fail, the call does not raise: check each `sCode`.

## Recurring Buys

```python
from typed_okx import OKX

async with OKX.new() as client:
  await client.trading_bot.recurring.place_order(
    {
      'stgyName': 'weekly',
      'recurringList': [{'ccy': 'BTC', 'ratio': '0.7'}, {'ccy': 'ETH', 'ratio': '0.3'}],
      'period': 'weekly',
      'recurringDay': '1',
      'recurringTime': '9',
      'timeZone': '0',
      'amt': '50',
      'investmentCcy': 'USDT',
      'tdMode': 'cash',
    }
  )
```

## Find A Lead Trader

```python
from typed_okx import OKX

async with OKX.new(public=True) as client:
  ranking = (await client.copy_trading.public_lead_traders(sort_type='pnl_ratio'))[0]
  for trader in ranking['ranks']:
    print(
      trader['uniqueCode'], trader['nickName'], trader['pnlRatio'], trader['winRatio']
    )

  code = ranking['ranks'][0]['uniqueCode']
  print(await client.copy_trading.public_stats(unique_code=code, last_days='3'))
  positions = await client.copy_trading.public_subpositions_history_paged(
    unique_code=code
  )
  print(len(positions))
```

## Copy A Trader

```python
from typed_okx import OKX

async with OKX.new() as client:
  await client.copy_trading.set_first_copy_settings(
    {
      'uniqueCode': 'your_lead_trader_code',
      'copyMgnMode': 'copy',
      'copyInstIdType': 'copy',
      'copyMode': 'fixed_amount',
      'copyAmt': '20',
      'copyTotalAmt': '200',
      'subPosCloseType': 'copy_close',
    }
  )
  print(await client.copy_trading.current_lead_traders())

  await client.copy_trading.stop_copy_trading(
    unique_code='your_lead_trader_code', sub_pos_close_type='market_close'
  )
```

`copyTotalAmt` is the most that you invest in this trader at any time. `subPosCloseType` says what happens to the open positions when you stop. To change the settings later, use `amend_copy_settings`.

If you are a lead trader, `current_subpositions` has the positions that others copy, and `profit_sharing_details` what you earned from them.

## Not Tested Live

The public data was tested, and also the lists of active and stopped bots, which were empty. Everything else follows OKX's documentation: starting, changing and stopping bots, their orders and positions, and the private methods of copy trading. OKX does not document what `trading_bot.signal.place_sub_order` returns, so its result has no precise type. **Start with a small amount.**
