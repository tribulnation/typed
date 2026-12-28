<p align="center">
  <a href="https://tribulnation.com/typed/phoenix">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://tribulnation.com/media/lockups/phoenix-dark.svg">
      <source media="(prefers-color-scheme: light)" srcset="https://tribulnation.com/media/lockups/phoenix-light.svg">
      <img alt="Typed Phoenix" src="https://tribulnation.com/media/lockups/phoenix-light.svg" width="520">
    </picture>
  </a>
</p>

<p align="center">
  <em>A fully typed, validated async client for Phoenix, the perpetual futures exchange on Solana.</em>
</p>

<p align="center">
  <a href="https://pypi.org/project/typed-phoenix/">
    <img src="https://img.shields.io/pypi/v/typed-phoenix.svg" alt="PyPI version">
  </a>
  <a href="https://pypi.org/project/typed-phoenix/">
    <img src="https://img.shields.io/pypi/pyversions/typed-phoenix.svg" alt="Python versions">
  </a>
  <a href="https://tribulnation.com/typed/phoenix">
    <img src="https://img.shields.io/badge/docs-live-black" alt="Docs">
  </a>
  <a href="https://github.com/tribulnation/typed/blob/main/packages/phoenix/LICENSE">
    <img src="https://img.shields.io/pypi/l/typed-phoenix.svg" alt="License">
  </a>
</p>

---

- **Documentation**: [https://tribulnation.com/typed/phoenix](https://tribulnation.com/typed/phoenix)
- **Source Code**: [https://github.com/tribulnation/typed/tree/main/packages/phoenix](https://github.com/tribulnation/typed/tree/main/packages/phoenix)

---

```python
import asyncio

from typed_phoenix import Phoenix

async def main():
  async with Phoenix.new(public=True) as client:
    sol = await client.exchange.market_latest_stats('SOL')
    print(sol['mark_price'], sol['annualized_funding_rate'])

asyncio.run(main())
```

## Why Typed Phoenix?

- **🎯 Precise Types**: Typed inputs and responses for the REST API, the WebSocket channels and the on-chain program, not `dict`/`Any`.
- **✅ Runtime Validation**: Responses and stream messages validated by default, not just typed on paper.
- **⚡ Async First**: Async HTTP, WebSocket and Solana calls, built for concurrent workflows.
- **📚 Full Surface**: Every documented REST route (except one that Phoenix deprecated), WebSocket channel and archive file, and the program's trading and collateral instructions.

## Installation

```bash
pip install typed-phoenix
```

## How It Works

Phoenix is a program on the Solana blockchain. Its API answers questions, and an order is a
Solana transaction that you sign with your wallet's key and send through a Solana node.

| Attribute | What it does | Needs |
| - | - | - |
| `client.exchange` | Markets, order books, candles, prices, funding, trading hours | Nothing, except `price_history`: a key |
| `client.trader` | Any trader's balances, positions, orders and history, and Phoenix's own order builders | Nothing, except `build_collateral_swap`: a key |
| `client.streams` | Live data over the WebSocket | Nothing, except `notifications`: a key |
| `client.history` | Files of past market data | Nothing |
| `client.contract` | Builds instructions: orders, collateral, account settings. `contract.views` reads the program's own margin figures | A wallet address; a node for `views` |
| `client.transactions` | Signs, sends, and tells how a transaction ended | A key and a node |
| `client.notifications`, `client.invite`, `client.auth` | Notifications, referral codes, login sessions | A key, for most |

## Real Money

Phoenix has no testnet: every transaction you send uses real funds. This client has placed,
cancelled and filled orders on mainnet, but only in small sizes and only in SOL. Its other
transactions have run only against Phoenix's own programs on a local copy. Read [What Has Been Tried](https://tribulnation.com/typed/phoenix/reference/what-has-been-tried) first, and start small.

## How To

- [Fetch Market Data](https://tribulnation.com/typed/phoenix/how-to/fetch-market-data)
- [Fetch Account Data](https://tribulnation.com/typed/phoenix/how-to/fetch-account-data)
- [Listen To Live Streams](https://tribulnation.com/typed/phoenix/how-to/listen-to-live-streams)
- [Paginate Through Results](https://tribulnation.com/typed/phoenix/how-to/paginate-through-results)
- [Open an Account](https://tribulnation.com/typed/phoenix/how-to/open-an-account)
- [Sign & Send Transactions](https://tribulnation.com/typed/phoenix/how-to/sign-and-send-transactions)
- [Place & Manage Orders](https://tribulnation.com/typed/phoenix/how-to/place-and-manage-orders)
- [Place Conditional & TWAP Orders](https://tribulnation.com/typed/phoenix/how-to/place-conditional-and-twap-orders)
- [Manage Collateral](https://tribulnation.com/typed/phoenix/how-to/manage-collateral)
- [Trade With a Separate Key](https://tribulnation.com/typed/phoenix/how-to/trade-with-a-separate-key)
- [Download the Archive](https://tribulnation.com/typed/phoenix/how-to/download-the-archive)

## Reference

- [Wallet & Node Setup](https://tribulnation.com/typed/phoenix/authenticated-setup)
- [What Has Been Tried](https://tribulnation.com/typed/phoenix/reference/what-has-been-tried)
- [Async Usage](https://tribulnation.com/typed/phoenix/reference/async-usage)
- [Error Handling](https://tribulnation.com/typed/phoenix/reference/error-handling)
- [Environment Variables](https://tribulnation.com/typed/phoenix/reference/env-vars)
- [Numbers & Units](https://tribulnation.com/typed/phoenix/reference/numbers)
- [Timestamps](https://tribulnation.com/typed/phoenix/reference/timestamps)

## Design Philosophy

Typed Phoenix follows the principles outlined in [this blog post](https://tribulnation.com/blog/clients).

*Details matter. Developer experience matters.*

## License

MIT — see [LICENSE](https://github.com/tribulnation/typed/blob/main/packages/phoenix/LICENSE).
