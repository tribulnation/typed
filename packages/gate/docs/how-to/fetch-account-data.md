# Fetch Account Data

These methods need an API key with read permission: see [API Keys Setup](../api-keys.md).

## Balances

```python
from typed_gate import Gate

async with Gate.new() as client:
  for account in await client.spot.accounts():
    print(account)

  print(await client.futures.accounts('usdt'))
  print(await client.wallet.total_balance())
```

If you use a unified account, read it with `client.account.unified.accounts()`. `client.account.unified.mode()` tells which mode you are in.

## Futures Positions

```python
from typed_gate import Gate

async with Gate.new() as client:
  for position in await client.futures.positions_paged('usdt', holding=True):
    print(position)
```

The size is [in contracts](fetch-market-data.md#perpetual-futures), and negative for a short position.

## Fills

```python
from typed_gate import Gate

async with Gate.new() as client:
  for fill in await client.spot.my_trades(currency_pair='BTC_USDT'):
    print(fill)

  for fill in await client.futures.my_trades('usdt', contract='BTC_USDT'):
    print(fill)
```

Without `from_` and `to`, Gate returns the last 7 days of spot fills. See [Paginate Through Results](paginate-through-results.md#lists-that-change) for longer histories.

## Account History

`account_book` lists every change of a balance: trades, fees, funding and transfers.

```python
from datetime import datetime, timedelta, timezone

from typed_gate import Gate

async with Gate.new() as client:
  yesterday = datetime.now(timezone.utc) - timedelta(days=1)
  print(await client.spot.account_book_paged(from_=yesterday))
  print(await client.futures.account_book_paged('usdt', from_=yesterday))
```

`_paged` returns all the pages: see [Paginate Through Results](paginate-through-results.md).

## Not Tested Live

**No private method has ever run on a real or test account**, only against a simulated Gate server. They follow Gate's documentation. If an answer does not match its type, the call raises `ValidationError`. Pass `validate=False` to receive it as sent.
