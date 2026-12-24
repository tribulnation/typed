<p align="center">
  <a href="https://tribulnation.com/typed/okx">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://tribulnation.com/media/lockups/okx-dark.svg">
      <source media="(prefers-color-scheme: light)" srcset="https://tribulnation.com/media/lockups/okx-light.svg">
      <img alt="Typed OKX" src="https://tribulnation.com/media/lockups/okx-light.svg" width="520">
    </picture>
  </a>
</p>

<p align="center">
  <em>A fully typed, validated async client for the OKX API.</em>
</p>

<p align="center">
  <a href="https://pypi.org/project/typed-okx/">
    <img src="https://img.shields.io/pypi/v/typed-okx.svg" alt="PyPI version">
  </a>
  <a href="https://pypi.org/project/typed-okx/">
    <img src="https://img.shields.io/pypi/pyversions/typed-okx.svg" alt="Python versions">
  </a>
  <a href="https://tribulnation.com/typed/okx">
    <img src="https://img.shields.io/badge/docs-live-black" alt="Docs">
  </a>
  <a href="https://github.com/tribulnation/typed/blob/main/packages/okx/LICENSE">
    <img src="https://img.shields.io/pypi/l/typed-okx.svg" alt="License">
  </a>
</p>

---

- **Documentation**: [https://tribulnation.com/typed/okx](https://tribulnation.com/typed/okx)
- **Source Code**: [https://github.com/tribulnation/typed/tree/main/packages/okx](https://github.com/tribulnation/typed/tree/main/packages/okx)

---

```python
import asyncio

from typed_okx import OKX


async def main():
  async with OKX.new(public=True) as client:
    ticker = (await client.market.ticker('BTC-USDT'))[0]
    print(ticker['last'], ticker['bidPx'], ticker['askPx'])


asyncio.run(main())
```

Public data needs no API key.

## Why Typed OKX?

- **🎯 Precise Types**: Every parameter and response field is typed: `Decimal` prices and sizes, `datetime` timestamps, closed sets of values as `Literal`.
- **✅ Runtime Validation**: HTTP responses, order replies and stream messages are validated by default, not just typed on paper.
- **⚡ Async First**: Async HTTP and WebSocket, for both data and order entry, built for concurrent workflows.
- **📚 Full Surface**: Trading, account, funding, market data, earn, loans, trading bots, copy trading, spreads and block trades, not just the popular methods: 423 over HTTP, plus 58 streams and order entry over WebSocket. The binary (SBE) interface too.

OKX's sites do not all offer the same: see [Sites & Coverage](https://tribulnation.com/typed/okx/reference/sites-and-coverage).

## Installation

```bash
pip install typed-okx
```

## Your Account

Set `OKX_API_KEY`, `OKX_API_SECRET` and `OKX_PASSPHRASE` ([API Keys Setup](https://tribulnation.com/typed/okx/api-keys)), and choose your site:

```python
from typed_okx import OKX

async with OKX.new(site='eea') as client:
  account = (await client.account.balance())[0]
  for balance in account['details']:
    print(balance['ccy'], balance['cashBal'])
```

OKX runs four separate sites, and an API key only works on the one where the account was registered: `site='global'` (the default), `'eea'`, `'us'` (US and Australia) or `'tr'` (Türkiye). Add `demo=True` for demo trading, which needs its own key.

## How To

- [Fetch Market Data](https://tribulnation.com/typed/okx/how-to/fetch-market-data)
- [Fetch Account Data](https://tribulnation.com/typed/okx/how-to/fetch-account-data)
- [Place & Manage Orders](https://tribulnation.com/typed/okx/how-to/place-and-manage-orders)
- [Paginate Through Results](https://tribulnation.com/typed/okx/how-to/paginate-through-results)
- [Listen To Live Streams](https://tribulnation.com/typed/okx/how-to/listen-to-live-streams)
- [Manage Deposits & Withdrawals](https://tribulnation.com/typed/okx/how-to/manage-deposits-and-withdrawals)
- [Manage Earn & Loans](https://tribulnation.com/typed/okx/how-to/manage-earn-and-loans)
- [Trade Spreads & Blocks](https://tribulnation.com/typed/okx/how-to/trade-spreads-and-blocks)
- [Run Bots & Copy Traders](https://tribulnation.com/typed/okx/how-to/run-bots-and-copy-traders)
- [Use The Binary Interface](https://tribulnation.com/typed/okx/how-to/use-the-binary-interface)

## Reference

- [API Keys Setup](https://tribulnation.com/typed/okx/api-keys)
- [Sites & Coverage](https://tribulnation.com/typed/okx/reference/sites-and-coverage)
- [Numbers & Empty Values](https://tribulnation.com/typed/okx/reference/numbers-and-empty-values)
- [Async Usage](https://tribulnation.com/typed/okx/reference/async-usage)
- [Error Handling](https://tribulnation.com/typed/okx/reference/error-handling)
- [Environment Variables](https://tribulnation.com/typed/okx/reference/env-vars)
- [Timestamps](https://tribulnation.com/typed/okx/reference/timestamps)

## Design Philosophy

Typed OKX follows the principles outlined in [this blog post](https://tribulnation.com/blog/clients).

*Details matter. Developer experience matters.*

## License

MIT — see [LICENSE](https://github.com/tribulnation/typed/blob/main/packages/okx/LICENSE).
