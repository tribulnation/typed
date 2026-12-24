# Typed BingX

> A fully typed, validated async client for the BingX API.

```python
from typed_bingx import BingX

async with BingX.new(public=True) as client:
  book = await client.swap.market.depth('BTC-USDT', limit=5)
  price, size = book['bids'][0]
  print(price, size)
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

Market data and announcements need no credentials. The rest needs an API key: see [API Keys Setup](api-keys.md).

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

If a reply differs from its type, the call raises `ValidationError`, and an order may already have been placed. See [Error Handling](reference/error-handling.md).

## How To

- [Fetch Market Data](how-to/fetch-market-data.md)
- [Fetch Account Data](how-to/fetch-account-data.md)
- [Place & Manage Orders](how-to/place-and-manage-orders.md)
- [Listen To Live Streams](how-to/listen-to-live-streams.md)
- [Paginate Through Results](how-to/paginate-through-results.md)
- [Manage Deposits & Withdrawals](how-to/manage-deposits-withdrawals.md)
- [Manage Earn Products](how-to/manage-earn-products.md)

## Reference

- [API Keys Setup](api-keys.md)
- [Async Usage](reference/async-usage.md)
- [Error Handling](reference/error-handling.md)
- [Environment Variables](reference/env-vars.md)
- [Timestamps](reference/timestamps.md)

## Design Philosophy

Typed BingX follows the principles outlined in [this blog post](https://tribulnation.com/blog/clients).

*Details matter. Developer experience matters.*
