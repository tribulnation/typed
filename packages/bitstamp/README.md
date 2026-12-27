<p align="center">
  <a href="https://tribulnation.com/typed/bitstamp">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://tribulnation.com/media/lockups/bitstamp-dark.svg">
      <source media="(prefers-color-scheme: light)" srcset="https://tribulnation.com/media/lockups/bitstamp-light.svg">
      <img alt="Typed Bitstamp" src="https://tribulnation.com/media/lockups/bitstamp-light.svg" width="520">
    </picture>
  </a>
</p>

<p align="center">
  <em>A fully typed, validated async client for the Bitstamp API.</em>
</p>

<p align="center">
  <a href="https://pypi.org/project/typed-bitstamp/">
    <img src="https://img.shields.io/pypi/v/typed-bitstamp.svg" alt="PyPI version">
  </a>
  <a href="https://pypi.org/project/typed-bitstamp/">
    <img src="https://img.shields.io/pypi/pyversions/typed-bitstamp.svg" alt="Python versions">
  </a>
  <a href="https://tribulnation.com/typed/bitstamp">
    <img src="https://img.shields.io/badge/docs-live-black" alt="Docs">
  </a>
  <a href="https://github.com/tribulnation/typed/blob/main/packages/bitstamp/LICENSE">
    <img src="https://img.shields.io/pypi/l/typed-bitstamp.svg" alt="License">
  </a>
</p>

---

- **Documentation**: [https://tribulnation.com/typed/bitstamp](https://tribulnation.com/typed/bitstamp)
- **Source Code**: [https://github.com/tribulnation/typed/tree/main/packages/bitstamp](https://github.com/tribulnation/typed/tree/main/packages/bitstamp)

---

```python
import asyncio

from typed_bitstamp import Bitstamp


async def main():
  async with Bitstamp.new(public=True) as client:
    ticker = await client.market.ticker('btcusd')
    print(ticker['last'], ticker['volume'])


asyncio.run(main())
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

[API Keys Setup](https://tribulnation.com/typed/bitstamp/api-keys) explains how to get a key.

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

- [Fetch Market Data](https://tribulnation.com/typed/bitstamp/how-to/fetch-market-data)
- [Fetch Account Data](https://tribulnation.com/typed/bitstamp/how-to/fetch-account-data)
- [Place & Manage Orders](https://tribulnation.com/typed/bitstamp/how-to/place-and-manage-orders)
- [Paginate Through Results](https://tribulnation.com/typed/bitstamp/how-to/paginate-through-results)
- [Listen To Live Streams](https://tribulnation.com/typed/bitstamp/how-to/listen-to-live-streams)
- [Manage Earn Products](https://tribulnation.com/typed/bitstamp/how-to/manage-earn-products)
- [Manage Deposit & Withdrawal Methods](https://tribulnation.com/typed/bitstamp/how-to/manage-deposit-withdrawal-methods)

## Reference

- [API Keys Setup](https://tribulnation.com/typed/bitstamp/api-keys)
- [Async Usage](https://tribulnation.com/typed/bitstamp/reference/async-usage)
- [Error Handling](https://tribulnation.com/typed/bitstamp/reference/error-handling)
- [Environment Variables](https://tribulnation.com/typed/bitstamp/reference/env-vars)
- [Timestamps](https://tribulnation.com/typed/bitstamp/reference/timestamps)

## Design Philosophy

Typed Bitstamp follows the principles outlined in [this blog post](https://tribulnation.com/blog/clients).

*Details matter. Developer experience matters.*

## License

MIT — see [LICENSE](https://github.com/tribulnation/typed/blob/main/packages/bitstamp/LICENSE).
