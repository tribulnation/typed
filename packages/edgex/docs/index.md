# Typed edgeX

> A fully typed, validated async client for the edgeX API.

```python
from typed_edgex import EdgeX

async with EdgeX.new(public=True) as client:
  [btc] = await client.quote.ticker('30000001')  # BTCUSDC
  print(btc['lastPrice'], btc['oraclePrice'], btc['fundingRate'])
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

- [Fetch Market Data](how-to/fetch-market-data.md)
- [Listen To Live Streams](how-to/listen-to-live-streams.md)
- [Place & Manage Orders](how-to/place-and-manage-orders.md)
- [Fetch Account Data](how-to/fetch-account-data.md)
- [Paginate Through Results](how-to/paginate-through-results.md)
- [Transfer & Withdraw](how-to/transfer-and-withdraw.md)

## Reference

- [Authenticated Setup](authenticated-setup.md)
- [Async Usage](reference/async-usage.md)
- [Error Handling](reference/error-handling.md)
- [Environment Variables](reference/env-vars.md)
- [Timestamps](reference/timestamps.md)

## Design Philosophy

Typed edgeX follows the principles outlined in [this blog post](https://tribulnation.com/blog/clients).

*Details matter. Developer experience matters.*
