# Typed Backpack

> A fully typed, validated async client for the Backpack API.

```python
from typed_backpack import Backpack

async with Backpack.new(public=True) as client:
  book = await client.markets.depth('SOL_USDC_PERP', limit='5')
  print(book['bids'][-1], book['asks'][0])
```

[Backpack](https://docs.backpack.exchange/) is an exchange for spot, futures and tokenized stocks,
with borrowing and lending, all in one account.

## Why Typed Backpack?

- **🎯 Precise Types**: Typed inputs and responses for every call and stream, so a limit order without a price fails type checking.
- **✅ Runtime Validation**: Responses and stream messages validated by default, with prices and quantities as exact `Decimal` and timestamps as `datetime`.
- **⚡ Async First**: Async HTTP, and one shared WebSocket connection for all streams, with signing done for you.
- **📚 Full Surface**: Markets, stocks, orders, positions, capital, borrowing and lending, requests for quote, vaults and 18 streams.

## Installation

```bash
pip install typed-backpack
```

## Your Account

Set `BACKPACK_API_SECRET` ([API Keys Setup](api-keys.md)), and pass `region='eu'` if you registered
at eu.backpack.exchange:

```python
from typed_backpack import Backpack

async with Backpack.new(region='eu') as client:
  for asset, balance in (await client.capital.balances()).items():
    print(asset, balance['available'], balance['locked'])
```

Backpack has no testnet, so start with small orders.

## How To

- [Fetch Market Data](how-to/fetch-market-data.md)
- [Listen To Live Streams](how-to/listen-to-live-streams.md)
- [Place & Manage Orders](how-to/place-and-manage-orders.md)
- [Fetch Account Data](how-to/fetch-account-data.md)
- [Paginate Through Results](how-to/paginate-through-results.md)
- [Deposit, Withdraw & Lend](how-to/deposit-withdraw-and-lend.md)

## Reference

- [API Keys Setup](api-keys.md)
- [Async Usage](reference/async-usage.md)
- [Error Handling](reference/error-handling.md)
- [Environment Variables](reference/env-vars.md)
- [Limits](reference/limits.md)
- [Timestamps](reference/timestamps.md)

## Design Philosophy

Typed Backpack follows the principles outlined in [this blog post](https://tribulnation.com/blog/clients).

*Details matter. Developer experience matters.*
