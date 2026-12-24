<p align="center">
  <a href="https://tribulnation.com/typed/edgex">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://tribulnation.com/media/lockups/edgex-dark.svg">
      <source media="(prefers-color-scheme: light)" srcset="https://tribulnation.com/media/lockups/edgex-light.svg">
      <img alt="Typed edgeX" src="https://tribulnation.com/media/lockups/edgex-light.svg" width="520">
    </picture>
  </a>
</p>

<p align="center">
  <em>A fully typed, validated async client for the edgeX API.</em>
</p>

<p align="center">
  <a href="https://pypi.org/project/typed-edgex/">
    <img src="https://img.shields.io/pypi/v/typed-edgex.svg" alt="PyPI version">
  </a>
  <a href="https://pypi.org/project/typed-edgex/">
    <img src="https://img.shields.io/pypi/pyversions/typed-edgex.svg" alt="Python versions">
  </a>
  <a href="https://tribulnation.com/typed/edgex">
    <img src="https://img.shields.io/badge/docs-live-black" alt="Docs">
  </a>
  <a href="https://github.com/tribulnation/typed/blob/main/packages/edgex/LICENSE">
    <img src="https://img.shields.io/pypi/l/typed-edgex.svg" alt="License">
  </a>
</p>

---

- **Documentation**: [https://tribulnation.com/typed/edgex](https://tribulnation.com/typed/edgex)
- **Source Code**: [https://github.com/tribulnation/typed/tree/main/packages/edgex](https://github.com/tribulnation/typed/tree/main/packages/edgex)

---

```python
import asyncio

from typed_edgex import EdgeX

async def main():
  async with EdgeX.new(public=True) as client:
    [btc] = await client.quote.ticker('30000001')  # BTCUSDC
    print(btc['lastPrice'], btc['oraclePrice'], btc['fundingRate'])

asyncio.run(main())
```

## Why Typed edgeX?

- **🎯 Precise Types**: Typed inputs and responses for REST calls and WebSocket streams, with one request type per kind of order (limit, market, stop, take-profit).
- **✅ Runtime Validation**: Responses and stream messages validated by default, with prices and sizes as exact `Decimal` and timestamps as `datetime`.
- **⚡ Async First**: Async HTTP and WebSocket streams, with order, transfer and withdrawal signing done for you.
- **📚 Full Surface**: Market data, funding, account, orders, transfers, deposits, withdrawals, and public and account streams.

## Installation

```bash
pip install typed-edgex
```

## How To

- [Fetch Market Data](https://tribulnation.com/typed/edgex/how-to/fetch-market-data)
- [Listen To Live Streams](https://tribulnation.com/typed/edgex/how-to/listen-to-live-streams)
- [Place & Manage Orders](https://tribulnation.com/typed/edgex/how-to/place-and-manage-orders)
- [Fetch Account Data](https://tribulnation.com/typed/edgex/how-to/fetch-account-data)
- [Paginate Through Results](https://tribulnation.com/typed/edgex/how-to/paginate-through-results)
- [Transfer & Withdraw](https://tribulnation.com/typed/edgex/how-to/transfer-and-withdraw)

## Reference

- [Authenticated Setup](https://tribulnation.com/typed/edgex/authenticated-setup)
- [Async Usage](https://tribulnation.com/typed/edgex/reference/async-usage)
- [Error Handling](https://tribulnation.com/typed/edgex/reference/error-handling)
- [Environment Variables](https://tribulnation.com/typed/edgex/reference/env-vars)
- [Timestamps](https://tribulnation.com/typed/edgex/reference/timestamps)

## Design Philosophy

Typed edgeX follows the principles outlined in [this blog post](https://tribulnation.com/blog/clients).

*Details matter. Developer experience matters.*

## License

MIT — see [LICENSE](https://github.com/tribulnation/typed/blob/main/packages/edgex/LICENSE).
