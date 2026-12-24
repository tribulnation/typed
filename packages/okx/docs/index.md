# Typed OKX

> A fully typed, validated async client for the OKX API.

```python
from typed_okx import OKX

async with OKX.new(public=True) as client:
  ticker = (await client.market.ticker('BTC-USDT'))[0]
  print(ticker['last'], ticker['bidPx'], ticker['askPx'])
```

Public data needs no API key.

## Why Typed OKX?

- **🎯 Precise Types**: Every parameter and response field is typed: `Decimal` prices and sizes, `datetime` timestamps, closed sets of values as `Literal`.
- **✅ Runtime Validation**: HTTP responses, order replies and stream messages are validated by default, not just typed on paper.
- **⚡ Async First**: Async HTTP and WebSocket, for both data and order entry, built for concurrent workflows.
- **📚 Full Surface**: Trading, account, funding, market data, earn, loans, trading bots, copy trading, spreads and block trades, not just the popular methods: 423 over HTTP, plus 58 streams and order entry over WebSocket. The binary (SBE) interface too.

OKX's sites do not all offer the same: see [Sites & Coverage](reference/sites-and-coverage.md).

## Installation

```bash
pip install typed-okx
```

## Your Account

Set `OKX_API_KEY`, `OKX_API_SECRET` and `OKX_PASSPHRASE` ([API Keys Setup](api-keys.md)), and choose your site:

```python
from typed_okx import OKX

async with OKX.new(site='eea') as client:
  account = (await client.account.balance())[0]
  for balance in account['details']:
    print(balance['ccy'], balance['cashBal'])
```

OKX runs four separate sites, and an API key only works on the one where the account was registered: `site='global'` (the default), `'eea'`, `'us'` (US and Australia) or `'tr'` (Türkiye). Add `demo=True` for demo trading, which needs its own key.

## How To

- [Fetch Market Data](how-to/fetch-market-data.md)
- [Fetch Account Data](how-to/fetch-account-data.md)
- [Place & Manage Orders](how-to/place-and-manage-orders.md)
- [Paginate Through Results](how-to/paginate-through-results.md)
- [Listen To Live Streams](how-to/listen-to-live-streams.md)
- [Manage Deposits & Withdrawals](how-to/manage-deposits-and-withdrawals.md)
- [Manage Earn & Loans](how-to/manage-earn-and-loans.md)
- [Trade Spreads & Blocks](how-to/trade-spreads-and-blocks.md)
- [Run Bots & Copy Traders](how-to/run-bots-and-copy-traders.md)
- [Use The Binary Interface](how-to/use-the-binary-interface.md)

## Reference

- [API Keys Setup](api-keys.md)
- [Sites & Coverage](reference/sites-and-coverage.md)
- [Numbers & Empty Values](reference/numbers-and-empty-values.md)
- [Async Usage](reference/async-usage.md)
- [Error Handling](reference/error-handling.md)
- [Environment Variables](reference/env-vars.md)
- [Timestamps](reference/timestamps.md)

## Design Philosophy

Typed OKX follows the principles outlined in [this blog post](https://tribulnation.com/blog/clients).

*Details matter. Developer experience matters.*
