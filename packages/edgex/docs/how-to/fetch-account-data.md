# Fetch Account Data

These calls need the API key, secret and passphrase, but no private key (see
[Authenticated Setup](../authenticated-setup.md)). They read the client's own account.

## Equity And Available Balance

```python
from typed_edgex import EdgeX

async with EdgeX.new() as client:
  asset = await client.account.asset()
  for balance in asset['collateralAssetModelList']:
    print(balance['coinId'], balance['totalEquity'], balance['availableAmount'])
```

`asset` returns the whole account at once: settings, balances and positions.
`client.account.collateral(['1000'])` returns only the balances of the coins you name, here USDC. Its `amount` counts what open positions
cost, so it can be negative while you are long. Use `totalEquity` for what the account is worth.

## Positions

```python
from typed_edgex import EdgeX

async with EdgeX.new() as client:
  asset = await client.account.asset()
  for position in asset['positionList']:
    print(position['contractId'], position['openSize'], position['openValue'])
  for position in asset['positionAssetList']:
    print(position['contractId'], position['avgEntryPrice'], position['liquidatePrice'])
    print(position['unrealizePnl'])
```

`openSize` is negative for a short.

## Fills

```python
from typed_edgex import EdgeX

async with EdgeX.new() as client:
  page = await client.order.fills(filter_contract_id_list=['30000001'], size=50)
  for fill in page['dataList']:
    print(fill['matchTime'], fill['orderSide'], fill['fillPrice'], fill['fillSize'])
    print(fill['fillFee'], fill['direction'])
```

## Funding, Deposits And Other Balance Changes

```python
from typed_edgex import EdgeX

async with EdgeX.new() as client:
  page = await client.account.collateral_transactions(
    filter_type_list=['POSITION_FUNDING', 'DEPOSIT', 'WITHDRAW'], size=50
  )
  for change in page['dataList']:
    print(change['createdTime'], change['type'], change['deltaAmount'])
```

Each call returns one page. To read them all, see
[Paginate Through Results](paginate-through-results.md).

Some numeric fields are an empty string when they do not apply, such as `fillPrice` on a
deposit. Their type says so: `Decimal | Literal['']`.

## Leverage And Margin Mode

```python
from decimal import Decimal
from typed_edgex import EdgeX

async with EdgeX.new() as client:
  await client.account.update_leverage(contract_id='30000001', leverage=Decimal('5'))
  await client.account.set_margin_mode(contract_id='30000001', margin_mode='1')
```

Changing leverage moves the liquidation price of open positions. Pass `contract_id='0'` to `update_leverage` to set the account's default. Margin mode is `'0'`
for cross and `'1'` for isolated, and changing it needs the signer key.
