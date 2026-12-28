# Fetch Account Data

These calls need an [API key](../api-keys.md).

## Balances And Collateral

```python
from typed_backpack import Backpack

async with Backpack.new() as client:
  for asset, balance in (await client.capital.balances()).items():
    print(asset, balance['available'], balance['locked'], balance['staked'])

  collateral = await client.capital.collateral()
  print(collateral['netEquity'], collateral['netEquityAvailable'])
```

Balances leave out what is lent: see `client.borrow_lend.positions()`.

## Positions

```python
from typed_backpack import Backpack

async with Backpack.new() as client:
  for position in await client.position.list():
    print(position['symbol'], position['netQuantity'], position['entryPrice'])
```

`netQuantity` is negative for a short.

## Orders, Fills And Funding

```python
from typed_backpack import Backpack

async with Backpack.new() as client:
  for fill in await client.order.fills(symbol='SOL_USDC_PERP', limit=50):
    print(fill['timestamp'], fill['side'], fill['price'], fill['quantity'], fill['fee'])

  for payment in await client.position.funding_payments('SOL_USDC_PERP'):
    print(payment['intervalEndTimestamp'], payment['quantity'])

  for order in await client.order.history(symbol='SOL_USDC_PERP'):
    print(order['createdAt'], order['status'])
```

Each call returns one page. To read every page, see
[Paginate Through Results](paginate-through-results.md).

## Settings And Limits

```python
from typed_backpack import Backpack

async with Backpack.new() as client:
  account = await client.account.get()
  print(account['leverageLimit'])

  limit = await client.account.max_order_quantity('SOL_USDC_PERP', side='Bid')
  print(limit['maxOrderQuantity'])
```

`client.account.update_settings` changes the settings.
