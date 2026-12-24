# Typed Pacifica

> A fully typed, validated async client for the Pacifica API.

```python
from typed_pacifica import Pacifica

async with Pacifica.new(public=True) as client:
  for market in await client.markets.prices():
    print(market['symbol'], market['mark'], market['funding'])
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
[Authenticated Setup](authenticated-setup.md)). Signed calls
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

- [Fetch Market Data](how-to/fetch-market-data.md)
- [Listen To Live Streams](how-to/listen-to-live-streams.md)
- [Place & Manage Orders](how-to/place-and-manage-orders.md)
- [Fetch Account Data](how-to/fetch-account-data.md)
- [Paginate Through Results](how-to/paginate-through-results.md)
- [Withdraw & Transfer](how-to/withdraw-and-transfer.md)

## Reference

- [Authenticated Setup](authenticated-setup.md)
- [Async Usage](reference/async-usage.md)
- [Error Handling](reference/error-handling.md)
- [Environment Variables](reference/env-vars.md)
- [Limits](reference/limits.md)
- [Timestamps](reference/timestamps.md)

## Design Philosophy

Typed Pacifica follows the principles outlined in [this blog post](https://tribulnation.com/blog/clients).

*Details matter. Developer experience matters.*
