<p align="center">
  <a href="https://tribulnation.com/typed/backpack">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://tribulnation.com/media/lockups/backpack-dark.svg">
      <source media="(prefers-color-scheme: light)" srcset="https://tribulnation.com/media/lockups/backpack-light.svg">
      <img alt="Typed Backpack" src="https://tribulnation.com/media/lockups/backpack-light.svg" width="520">
    </picture>
  </a>
</p>

<p align="center">
  <em>A fully typed, validated async client for the Backpack API.</em>
</p>

<p align="center">
  <a href="https://pypi.org/project/typed-backpack/">
    <img src="https://img.shields.io/pypi/v/typed-backpack.svg" alt="PyPI version">
  </a>
  <a href="https://pypi.org/project/typed-backpack/">
    <img src="https://img.shields.io/pypi/pyversions/typed-backpack.svg" alt="Python versions">
  </a>
  <a href="https://tribulnation.com/typed/backpack">
    <img src="https://img.shields.io/badge/docs-live-black" alt="Docs">
  </a>
  <a href="https://github.com/tribulnation/typed/blob/main/packages/backpack/LICENSE">
    <img src="https://img.shields.io/pypi/l/typed-backpack.svg" alt="License">
  </a>
</p>

---

- **Documentation**: [https://tribulnation.com/typed/backpack](https://tribulnation.com/typed/backpack)
- **Source Code**: [https://github.com/tribulnation/typed/tree/main/packages/backpack](https://github.com/tribulnation/typed/tree/main/packages/backpack)

---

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

Set `BACKPACK_API_SECRET` ([API Keys Setup](https://tribulnation.com/typed/backpack/api-keys)), and pass `region='eu'` if you registered
at eu.backpack.exchange:

```python
from typed_backpack import Backpack

async with Backpack.new(region='eu') as client:
  for asset, balance in (await client.capital.balances()).items():
    print(asset, balance['available'], balance['locked'])
```

Backpack has no testnet, so start with small orders.

## How To

- [Fetch Market Data](https://tribulnation.com/typed/backpack/how-to/fetch-market-data)
- [Listen To Live Streams](https://tribulnation.com/typed/backpack/how-to/listen-to-live-streams)
- [Place & Manage Orders](https://tribulnation.com/typed/backpack/how-to/place-and-manage-orders)
- [Fetch Account Data](https://tribulnation.com/typed/backpack/how-to/fetch-account-data)
- [Paginate Through Results](https://tribulnation.com/typed/backpack/how-to/paginate-through-results)
- [Deposit, Withdraw & Lend](https://tribulnation.com/typed/backpack/how-to/deposit-withdraw-and-lend)

## Reference

- [API Keys Setup](https://tribulnation.com/typed/backpack/api-keys)
- [Async Usage](https://tribulnation.com/typed/backpack/reference/async-usage)
- [Error Handling](https://tribulnation.com/typed/backpack/reference/error-handling)
- [Environment Variables](https://tribulnation.com/typed/backpack/reference/env-vars)
- [Limits](https://tribulnation.com/typed/backpack/reference/limits)
- [Timestamps](https://tribulnation.com/typed/backpack/reference/timestamps)

## Design Philosophy

Typed Backpack follows the principles outlined in [this blog post](https://tribulnation.com/blog/clients).

*Details matter. Developer experience matters.*

## License

MIT — see [LICENSE](https://github.com/tribulnation/typed/blob/main/packages/backpack/LICENSE).
