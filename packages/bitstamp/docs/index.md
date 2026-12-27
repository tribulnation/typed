# Typed Bitstamp

> A fully typed, validated async client for the Bitstamp API.

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new(public=True) as client:
  ticker = await client.market.ticker('btcusd')
  print(ticker['last'], ticker['volume'])
```

Market data is public, so this example needs no API key.

> **What has been tested:** public calls and public streams were run live against Bitstamp. On a real
> account, 15 of the 79 signed calls have run: spot limit orders were placed, looked up, canceled and
> executed, and balances, trading fees, transactions and orders were read. Open orders were only
> read with none open. The private streams accepted the subscription, but no message has been seen.
> Everything else has never been run, including perpetual orders and positions, stop orders,
> deposits, withdrawals and Earn.

## Why Typed Bitstamp?

- **🎯 Precise Types**: Every parameter, response and stream message has its own type, with `Decimal` prices and `datetime` timestamps, not `dict`/`Any`.
- **✅ Runtime Validation**: HTTP responses and WebSocket messages are validated by default, not just typed on paper.
- **⚡ Async First**: Async HTTP and WebSocket streams, built for concurrent workflows.
- **📚 Full Surface**: 94 HTTP operations and 14 WebSocket channels, covering spot, perpetual futures, Earn, deposits, withdrawals and the travel rule.

## Installation

```bash
pip install typed-bitstamp
```

It needs Python 3.10 or later.

## Authenticated Calls

Set `BITSTAMP_API_KEY` and `BITSTAMP_API_SECRET`, then leave out `public=True`:

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  for balance in await client.account.balances.account_balances():
    print(balance['currency'], balance['available'])
```

[API Keys Setup](api-keys.md) explains how to get a key.

## What Is Where

| Section | Contents |
|---|---|
| `client.market` | Tickers, order books, trades, candles, markets, currencies, funding rates |
| `client.orders` | Placing, replacing, canceling and querying orders, on spot and perpetual markets |
| `client.derivatives` | Positions, margin, leverage and trades on perpetual futures |
| `client.account` | Balances, fees and transactions |
| `client.earn` | Staking and lending |
| `client.wallet` | Deposits, withdrawals, transfers between accounts, instant conversion |
| `client.travel_rule` | Contacts and address checks for crypto transfers |
| `client.security` | Revoking API keys |
| `client.streams` | WebSocket channels: `public` for market data, `private` for your account |

Spot markets are named like `btcusd`, and perpetual futures like `btcusd-perp`.

## How To

- [Fetch Market Data](how-to/fetch-market-data.md)
- [Fetch Account Data](how-to/fetch-account-data.md)
- [Place & Manage Orders](how-to/place-and-manage-orders.md)
- [Paginate Through Results](how-to/paginate-through-results.md)
- [Listen To Live Streams](how-to/listen-to-live-streams.md)
- [Manage Earn Products](how-to/manage-earn-products.md)
- [Manage Deposit & Withdrawal Methods](how-to/manage-deposit-withdrawal-methods.md)

## Reference

- [API Keys Setup](api-keys.md)
- [Async Usage](reference/async-usage.md)
- [Error Handling](reference/error-handling.md)
- [Environment Variables](reference/env-vars.md)
- [Timestamps](reference/timestamps.md)

## Design Philosophy

Typed Bitstamp follows the principles outlined in [this blog post](https://tribulnation.com/blog/clients).

*Details matter. Developer experience matters.*
