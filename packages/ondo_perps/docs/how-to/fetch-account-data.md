# Fetch Account Data

These calls need an API key, of any permission. See [Authenticated Setup](../authenticated-setup.md).

## Balance And Margin

```python
from typed_ondo_perps import OndoPerps

async with OndoPerps.new() as client:
  balance = await client.margin_account.balance()
  print(balance['marginBalance'], balance['availableMargin'], balance['unrealizedPnl'])

  for coin in await client.spot.balances.list():
    print(coin['coin'], coin['total'], coin['free'])
```

## Positions

```python
from typed_ondo_perps import OndoPerps

async with OndoPerps.new() as client:
  for position in await client.positions.list():
    print(position['market'], position['direction'], position['netQuantity'])
    print(position['averageEntryPrice'], position['liquidationPrice'], position['unrealizedPnl'])

  for leverage in await client.positions.leverage():
    print(leverage['market'], leverage['leverage'])
```

## Orders And Fills

```python
from typed_ondo_perps import OndoPerps

async with OndoPerps.new() as client:
  orders = await client.orders.list(market='XAU-USD.P', limit=50)
  for order in orders['result']:
    print(order['orderId'], order['status'], order['price'], order['filledSize'])

  fills = await client.fills.list(market='XAU-USD.P', limit=50)
  for fill in fills['result']:
    print(fill['time'], fill['side'], fill['price'], fill['size'], fill['fee'])
```

A partly filled order is still `open`, with its `filledSize` above zero.

## Funding And Performance

```python
from typed_ondo_perps import OndoPerps

async with OndoPerps.new() as client:
  payments = await client.funding_rate.payments(limit=50)
  for payment in payments['result']:
    print(payment)

  summary = await client.portfolio.summary()
  print(summary)
```

Each history call returns one page. To read every page, see
[Paginate Through Results](paginate-through-results.md). Orders, fills, funding payments, deposits
and withdrawals can also be exported as CSV text, for example with `client.orders.csv()`.
