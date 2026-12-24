# Manage Earn Products

`client.wealth` covers dual investment: you invest an asset, earn interest, and are paid in one of
two assets, depending on a price when it expires. It needs an API key. See
[API Keys Setup](../api-keys.md).

**Only `positions` has been seen working**, on an account without any. The types follow BingX's
documentation. When `invest_asset_list` was tried, BingX always answered with the error `100400`,
"Unstable internet connection".

## Find A Product And Get A Quote

`CALL` is to sell high, and `PUT` to buy low. A quote buys nothing:

```python
from typed_bingx import BingX

async with BingX.new() as client:
  products = await client.wealth.invest_asset_list(
    investment_asset='BTC', exercise_asset='USDT', direction='CALL'
  )
  for group in products['subVos']:
    for product in group['items']:
      print(group['timeDesc'], product['strikePrice'], product['apy'])

  product = products['subVos'][0]['items'][0]
  quote = await client.wealth.quote(
    product['sku'], strike_price=product['strikePrice'], product_id=product['productId']
  )
  if quote['bizCode'] == 0:
    print(quote['quoteId'], quote['apy'], quote['minAmount'], quote['expiryTime'])
  else:
    print('No quote:', quote['msg'])
```

## Invest

`client.wealth.place_order` buys the product at the terms of the quote. It takes the `amount`, and
the `sku`, `product_id`, `strike_price` and `quote_id` of the quote.

- It invests real funds until the product expires. There is no demo trading and no call to redeem
  early.
- It can succeed with a failed order: check that `bizCode` is 0, and `msg` for the reason.
- After an error, or without a `bizCode`, the order may have been placed. Look for it in `positions` and `order_history`
  before you try again.

## Positions And History

```python
from typed_bingx import BingX

async with BingX.new() as client:
  for position in await client.wealth.positions():
    print(position['orderNo'], position['amount'], position['expiryTime'])

  for order in await client.wealth.order_history_paged(page_size=100):
    print(order['orderNo'], order['settleAmount'], order['settleAssetName'])
```
