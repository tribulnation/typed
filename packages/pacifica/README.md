<p align="center">
  <a href="https://tribulnation.com/typed/pacifica">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://tribulnation.com/media/lockups/pacifica-dark.svg">
      <source media="(prefers-color-scheme: light)" srcset="https://tribulnation.com/media/lockups/pacifica-light.svg">
      <img alt="Typed Pacifica" src="https://tribulnation.com/media/lockups/pacifica-light.svg" width="520">
    </picture>
  </a>
</p>

<p align="center">
  <em>A fully typed, validated async client for the Pacifica API.</em>
</p>

<p align="center">
  <a href="https://pypi.org/project/typed-pacifica/">
    <img src="https://img.shields.io/pypi/v/typed-pacifica.svg" alt="PyPI version">
  </a>
  <a href="https://pypi.org/project/typed-pacifica/">
    <img src="https://img.shields.io/pypi/pyversions/typed-pacifica.svg" alt="Python versions">
  </a>
  <a href="https://tribulnation.com/typed/pacifica">
    <img src="https://img.shields.io/badge/docs-live-black" alt="Docs">
  </a>
  <a href="https://github.com/tribulnation/typed/blob/main/packages/pacifica/LICENSE">
    <img src="https://img.shields.io/pypi/l/typed-pacifica.svg" alt="License">
  </a>
</p>

---

- **Documentation**: [https://tribulnation.com/typed/pacifica](https://tribulnation.com/typed/pacifica)
- **Source Code**: [https://github.com/tribulnation/typed/tree/main/packages/pacifica](https://github.com/tribulnation/typed/tree/main/packages/pacifica)

---

```python
import asyncio

from typed_pacifica import Pacifica

async def main():
  async with Pacifica.new(public=True) as client:
    for market in await client.markets.prices():
      print(market['symbol'], market['mark'], market['funding'])

asyncio.run(main())
```

[Pacifica](https://docs.pacifica.fi/api-documentation/api) is a perpetual futures and spot
exchange for Solana and EVM accounts. The client covers its REST API and its WebSocket.

## Why Typed Pacifica?

- **🎯 Precise Types**: Typed inputs and responses for every REST call, stream and WebSocket order, so an `IOC` order with an expiry fails type checking.
- **✅ Runtime Validation**: Responses and stream messages validated by default, with prices and amounts as exact `Decimal` and timestamps as `datetime`.
- **⚡ Async First**: Async HTTP, and one shared WebSocket connection for streams and orders, with Solana and EVM signing done for you.
- **📚 Full Surface**: Markets, account, orders, order strategies, TWAP, spot, vaults, subaccounts, agent keys, two-factor authentication, notifications and the builder program.

## Installation

```bash
pip install typed-pacifica
```

## Quickstart

Reading market data needs no account, as above. To read an account, give its address:

```python
from typed_pacifica import Pacifica

async with Pacifica.new(account='YOUR_ACCOUNT_ADDRESS') as client:
  info = await client.account.info()
  print(info['account_equity'], info['available_to_spend'])
```

To trade, set `PACIFICA_ACCOUNT` and `PACIFICA_PRIVATE_KEY` (see
[Authenticated Setup](https://tribulnation.com/typed/pacifica/authenticated-setup)). Signed calls
have been run on testnet, and one small order cycle on mainnet, both with EVM accounts, so start on
testnet or with small orders.
`Pacifica.new()` uses mainnet and real funds; `Pacifica.new(network="testnet")` uses
testnet, with its own `PACIFICA_TESTNET_*` variables.

This places a post-only limit order:

```python
from decimal import Decimal
from typed_pacifica import Pacifica

async with Pacifica.new() as client:
  order = await client.orders.create_limit({
    'symbol': 'BTC',
    'side': 'bid',
    'price': Decimal('40000'),
    'amount': Decimal('0.001'),
    'tif': 'ALO',
    'reduce_only': False,
  })
  print(order['order_id'])
```

Streams work with or without an account:

```python
from typed_pacifica import Pacifica

async with Pacifica.new(public=True) as client:
  async with client.streams.bbo('BTC') as stream:
    async for quote in stream:
      print(quote['b'], quote['a'])
```

## How To

- [Fetch Market Data](https://tribulnation.com/typed/pacifica/how-to/fetch-market-data)
- [Listen To Live Streams](https://tribulnation.com/typed/pacifica/how-to/listen-to-live-streams)
- [Place & Manage Orders](https://tribulnation.com/typed/pacifica/how-to/place-and-manage-orders)
- [Fetch Account Data](https://tribulnation.com/typed/pacifica/how-to/fetch-account-data)
- [Paginate Through Results](https://tribulnation.com/typed/pacifica/how-to/paginate-through-results)
- [Withdraw & Transfer](https://tribulnation.com/typed/pacifica/how-to/withdraw-and-transfer)

## Reference

- [Authenticated Setup](https://tribulnation.com/typed/pacifica/authenticated-setup)
- [Async Usage](https://tribulnation.com/typed/pacifica/reference/async-usage)
- [Error Handling](https://tribulnation.com/typed/pacifica/reference/error-handling)
- [Environment Variables](https://tribulnation.com/typed/pacifica/reference/env-vars)
- [Limits](https://tribulnation.com/typed/pacifica/reference/limits)
- [Timestamps](https://tribulnation.com/typed/pacifica/reference/timestamps)

## Design Philosophy

Typed Pacifica follows the principles outlined in [this blog post](https://tribulnation.com/blog/clients).

*Details matter. Developer experience matters.*

## License

MIT. See [LICENSE](https://github.com/tribulnation/typed/blob/main/packages/pacifica/LICENSE).
