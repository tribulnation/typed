<p align="center">
  <a href="https://tribulnation.com/typed/variational">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://tribulnation.com/media/lockups/variational-dark.svg">
      <source media="(prefers-color-scheme: light)" srcset="https://tribulnation.com/media/lockups/variational-light.svg">
      <img alt="Typed Variational" src="https://tribulnation.com/media/lockups/variational-light.svg" width="520">
    </picture>
  </a>
</p>

<p align="center">
  <em>A fully typed, validated async client for the Variational API.</em>
</p>

<p align="center">
  <a href="https://pypi.org/project/typed-variational/">
    <img src="https://img.shields.io/pypi/v/typed-variational.svg" alt="PyPI version">
  </a>
  <a href="https://pypi.org/project/typed-variational/">
    <img src="https://img.shields.io/pypi/pyversions/typed-variational.svg" alt="Python versions">
  </a>
  <a href="https://tribulnation.com/typed/variational">
    <img src="https://img.shields.io/badge/docs-live-black" alt="Docs">
  </a>
  <a href="https://github.com/tribulnation/typed/blob/main/packages/variational/LICENSE">
    <img src="https://img.shields.io/pypi/l/typed-variational.svg" alt="License">
  </a>
</p>

---

- **Documentation**: [https://tribulnation.com/typed/variational](https://tribulnation.com/typed/variational)
- **Source Code**: [https://github.com/tribulnation/typed/tree/main/packages/variational](https://github.com/tribulnation/typed/tree/main/packages/variational)

---

```python
import asyncio

from typed_variational import Variational


async def main():
  async with Variational.new(public=True) as client:
    stats = await client.legacy.stats()
    for market in stats['listings']:
      print(market['ticker'], market['mark_price'], market['volume_24h'])


asyncio.run(main())
```

This call needs no API key. Every other one does.

Variational's trading API is in early access: testnet is open, with mainnet to follow. Every call has run on testnet, and none of the trading API on mainnet.

## Why Typed Variational?

- **🎯 Precise Types**: Every parameter and response field is typed: `Decimal` prices and sizes, `datetime` timestamps, and each order type with exactly the fields it takes.
- **✅ Runtime Validation**: Responses are validated by default, not just typed on paper, and a misspelled order field is refused before it is sent.
- **⚡ Async First**: Async HTTP, with every request signed for you, built for concurrent workflows.
- **📚 Full Surface**: Every call of the trading API, and the older public API with funding rates, open interest and quotes.

## Installation

```bash
pip install typed-variational
```

## Your Account

Set `VARIATIONAL_TESTNET_PRIVATE_KEY` ([API Keys Setup](https://tribulnation.com/typed/variational/api-keys)), then:

```python
from typed_variational import Variational

async with Variational.new(environment='testnet') as client:
  account = await client.account.summary()
  print(account['equity'], account['cross']['available'])
```

## How To

- [Fetch Market Data](https://tribulnation.com/typed/variational/how-to/fetch-market-data)
- [Fetch Account Data](https://tribulnation.com/typed/variational/how-to/fetch-account-data)
- [Place & Manage Orders](https://tribulnation.com/typed/variational/how-to/place-and-manage-orders)
- [Paginate Through Results](https://tribulnation.com/typed/variational/how-to/paginate-through-results)

## Reference

- [API Keys Setup](https://tribulnation.com/typed/variational/api-keys)
- [Async Usage](https://tribulnation.com/typed/variational/reference/async-usage)
- [Error Handling](https://tribulnation.com/typed/variational/reference/error-handling)
- [Environment Variables](https://tribulnation.com/typed/variational/reference/env-vars)
- [Timestamps](https://tribulnation.com/typed/variational/reference/timestamps)

## Design Philosophy

Typed Variational follows the principles outlined in [this blog post](https://tribulnation.com/blog/clients).

*Details matter. Developer experience matters.*

## License

MIT — see [LICENSE](https://github.com/tribulnation/typed/blob/main/packages/variational/LICENSE).
