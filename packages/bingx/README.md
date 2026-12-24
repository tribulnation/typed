<p align="center">
  <a href="https://tribulnation.com/typed/bingx">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://tribulnation.com/media/lockups/bingx-dark.svg">
      <source media="(prefers-color-scheme: light)" srcset="https://tribulnation.com/media/lockups/bingx-light.svg">
      <img alt="Typed BingX" src="https://tribulnation.com/media/lockups/bingx-light.svg" width="520">
    </picture>
  </a>
</p>

<p align="center">
  <em>A fully typed, validated async client for the BingX API.</em>
</p>

<p align="center">
  <a href="https://pypi.org/project/typed-bingx/">
    <img src="https://img.shields.io/pypi/v/typed-bingx.svg" alt="PyPI version">
  </a>
  <a href="https://pypi.org/project/typed-bingx/">
    <img src="https://img.shields.io/pypi/pyversions/typed-bingx.svg" alt="Python versions">
  </a>
  <a href="https://tribulnation.com/typed/bingx">
    <img src="https://img.shields.io/badge/docs-live-black" alt="Docs">
  </a>
  <a href="https://github.com/tribulnation/typed/blob/main/packages/bingx/LICENSE">
    <img src="https://img.shields.io/pypi/l/typed-bingx.svg" alt="License">
  </a>
</p>

---

- **Documentation**: [https://tribulnation.com/typed/bingx](https://tribulnation.com/typed/bingx)
- **Source Code**: [https://github.com/tribulnation/typed/tree/main/packages/bingx](https://github.com/tribulnation/typed/tree/main/packages/bingx)

---

```python
import asyncio

from typed_bingx import BingX

async def main():
  async with BingX.new(public=True) as client:
    book = await client.swap.market.depth('BTC-USDT', limit=5)
    price, size = book['bids'][0]
    print(price, size)

asyncio.run(main())
```

One `BingX` client covers the whole API:

- `client.swap`: USDT-M perpetuals, settled in USDT or USDC, with demo trading
- `client.cswap`: Coin-M perpetuals, settled in the coin itself
- `client.spot`: spot trading
- `client.standard`: standard futures, read-only
- `client.wallet`: balances, transfers, deposits and withdrawals
- `client.sub_accounts`, `client.account`: sub-accounts, and the permissions of your API key
- `client.wealth`: dual investment
- `client.copy_trading`, `client.signals`, `client.agent`: tools for lead traders, signal providers and agents
- `client.common`: announcements and campaigns
- `client.listen_key`: listen keys, which the private streams manage for you

Market data and announcements need no credentials. The rest needs an API key: see [API Keys Setup](https://tribulnation.com/typed/bingx/api-keys).

## Why Typed BingX?

- **🎯 Precise Types**: Typed orders, `Decimal` amounts and `datetime` timestamps across perpetuals, spot, wallet and the rest, not `dict`/`Any`.
- **✅ Runtime Validation**: Every HTTP response and WebSocket message is validated by default, not just typed on paper.
- **⚡ Async First**: Async HTTP, plus WebSocket market data and account events, built for concurrent workflows.
- **📚 Full Surface**: Every section of BingX's API, including TWAP and OCO orders, sub-accounts, copy trading and dual investment.

## Installation

```bash
pip install typed-bingx
```

## What Has Been Tested

- **Public market data**, over HTTP and WebSocket, was checked against BingX's real replies.
- **USDT-M orders** were tried on demo trading only: placing one of every type of `place_order`, batches, queries, cancellations, replacements, partial fills and the events of orders and balances. TWAP orders were not tried.
- **Private reads** were called on a real account. Many had nothing to return there, such as open positions and Coin-M orders, so those rows follow BingX's documentation.
- **Spot limit orders** were placed, filled, queried and cancelled on a real account, and their events and those of the balances were received. One transfer between two balances was sent.
- **Everything else** follows BingX's documentation: no Coin-M order, withdrawal or dual investment purchase has been sent, nor any other spot order.

If a reply differs from its type, the call raises `ValidationError`, and an order may already have been placed. See [Error Handling](https://tribulnation.com/typed/bingx/reference/error-handling).

## How To

- [Fetch Market Data](https://tribulnation.com/typed/bingx/how-to/fetch-market-data)
- [Fetch Account Data](https://tribulnation.com/typed/bingx/how-to/fetch-account-data)
- [Place & Manage Orders](https://tribulnation.com/typed/bingx/how-to/place-and-manage-orders)
- [Listen To Live Streams](https://tribulnation.com/typed/bingx/how-to/listen-to-live-streams)
- [Paginate Through Results](https://tribulnation.com/typed/bingx/how-to/paginate-through-results)
- [Manage Deposits & Withdrawals](https://tribulnation.com/typed/bingx/how-to/manage-deposits-withdrawals)
- [Manage Earn Products](https://tribulnation.com/typed/bingx/how-to/manage-earn-products)

## Reference

- [API Keys Setup](https://tribulnation.com/typed/bingx/api-keys)
- [Async Usage](https://tribulnation.com/typed/bingx/reference/async-usage)
- [Error Handling](https://tribulnation.com/typed/bingx/reference/error-handling)
- [Environment Variables](https://tribulnation.com/typed/bingx/reference/env-vars)
- [Timestamps](https://tribulnation.com/typed/bingx/reference/timestamps)

## Design Philosophy

Typed BingX follows the principles outlined in [this blog post](https://tribulnation.com/blog/clients).

*Details matter. Developer experience matters.*

## License

MIT — see [LICENSE](https://github.com/tribulnation/typed/blob/main/packages/bingx/LICENSE).
