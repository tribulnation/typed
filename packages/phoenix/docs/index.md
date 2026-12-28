# Typed Phoenix

> A fully typed, validated async client for Phoenix, the perpetual futures exchange on Solana.

```python
from typed_phoenix import Phoenix

async with Phoenix.new(public=True) as client:
  sol = await client.exchange.market_latest_stats('SOL')
  print(sol['mark_price'], sol['annualized_funding_rate'])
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
transactions have run only against Phoenix's own programs on a local copy. Read [What Has Been Tried](reference/what-has-been-tried.md) first, and start small.

## How To

- [Fetch Market Data](how-to/fetch-market-data.md)
- [Fetch Account Data](how-to/fetch-account-data.md)
- [Listen To Live Streams](how-to/listen-to-live-streams.md)
- [Paginate Through Results](how-to/paginate-through-results.md)
- [Open an Account](how-to/open-an-account.md)
- [Sign & Send Transactions](how-to/sign-and-send-transactions.md)
- [Place & Manage Orders](how-to/place-and-manage-orders.md)
- [Place Conditional & TWAP Orders](how-to/place-conditional-and-twap-orders.md)
- [Manage Collateral](how-to/manage-collateral.md)
- [Trade With a Separate Key](how-to/trade-with-a-separate-key.md)
- [Download the Archive](how-to/download-the-archive.md)

## Reference

- [Wallet & Node Setup](authenticated-setup.md)
- [What Has Been Tried](reference/what-has-been-tried.md)
- [Async Usage](reference/async-usage.md)
- [Error Handling](reference/error-handling.md)
- [Environment Variables](reference/env-vars.md)
- [Numbers & Units](reference/numbers.md)
- [Timestamps](reference/timestamps.md)

## Design Philosophy

Typed Phoenix follows the principles outlined in [this blog post](https://tribulnation.com/blog/clients).

*Details matter. Developer experience matters.*
