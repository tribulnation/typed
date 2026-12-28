# Typed Variational

> A fully typed, validated async client for the Variational API.

```python
from typed_variational import Variational

async with Variational.new(public=True) as client:
  stats = await client.legacy.stats()
  for market in stats['listings']:
    print(market['ticker'], market['mark_price'], market['volume_24h'])
```

This call needs no API key. Every other one does.

Variational's trading API is in early access: testnet is open, with mainnet to follow. Every call has run on testnet, and none of the trading API on mainnet.

## Why Typed Variational?

- **🎯 Precise Types**: Every parameter and response field is typed: `Decimal` prices and sizes, `datetime` timestamps, and each order type with exactly the fields it takes.
- **✅ Runtime Validation**: Responses are validated by default, not just typed on paper, and a misspelled order field is refused before it is sent.
- **⚡ Async First**: Async HTTP, with every request signed for you, built for concurrent workflows.
- **📚 Full Surface**: Every call of the trading API, and the older public API with funding rates, open interest and quotes.

## Installation

```bash
pip install typed-variational
```

## Your Account

Set `VARIATIONAL_TESTNET_PRIVATE_KEY` ([API Keys Setup](api-keys.md)), then:

```python
from typed_variational import Variational

async with Variational.new(environment='testnet') as client:
  account = await client.account.summary()
  print(account['equity'], account['cross']['available'])
```

## How To

- [Fetch Market Data](how-to/fetch-market-data.md)
- [Fetch Account Data](how-to/fetch-account-data.md)
- [Place & Manage Orders](how-to/place-and-manage-orders.md)
- [Paginate Through Results](how-to/paginate-through-results.md)

## Reference

- [API Keys Setup](api-keys.md)
- [Async Usage](reference/async-usage.md)
- [Error Handling](reference/error-handling.md)
- [Environment Variables](reference/env-vars.md)
- [Timestamps](reference/timestamps.md)

## Design Philosophy

Typed Variational follows the principles outlined in [this blog post](https://tribulnation.com/blog/clients).

*Details matter. Developer experience matters.*
