<p align="center">
  <a href="https://tribulnation.com/typed/ondo_perps">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://tribulnation.com/media/lockups/ondo-perps-dark.svg">
      <source media="(prefers-color-scheme: light)" srcset="https://tribulnation.com/media/lockups/ondo-perps-light.svg">
      <img alt="Typed Ondo Perps" src="https://tribulnation.com/media/lockups/ondo-perps-light.svg" width="520">
    </picture>
  </a>
</p>

<p align="center">
  <em>A fully typed, validated async client for the Ondo Perps API.</em>
</p>

<p align="center">
  <a href="https://pypi.org/project/typed-ondo-perps/">
    <img src="https://img.shields.io/pypi/v/typed-ondo-perps.svg" alt="PyPI version">
  </a>
  <a href="https://pypi.org/project/typed-ondo-perps/">
    <img src="https://img.shields.io/pypi/pyversions/typed-ondo-perps.svg" alt="Python versions">
  </a>
  <a href="https://tribulnation.com/typed/ondo_perps">
    <img src="https://img.shields.io/badge/docs-live-black" alt="Docs">
  </a>
  <a href="https://github.com/tribulnation/typed/blob/main/packages/ondo_perps/LICENSE">
    <img src="https://img.shields.io/pypi/l/typed-ondo-perps.svg" alt="License">
  </a>
</p>

---

- **Documentation**: [https://tribulnation.com/typed/ondo_perps](https://tribulnation.com/typed/ondo_perps)
- **Source Code**: [https://github.com/tribulnation/typed/tree/main/packages/ondo_perps](https://github.com/tribulnation/typed/tree/main/packages/ondo_perps)

---

```python
import asyncio

from typed_ondo_perps import OndoPerps

async def main():
  async with OndoPerps.new(public=True) as client:
    for market in await client.market_data.contracts():
      print(market['market'], market['lastPrice'], market['fundingRate'])

asyncio.run(main())
```

[Ondo Perps](https://docs.ondoperps.xyz) is a perpetual futures exchange on stocks, metals,
commodities and crypto, with a spot market. The client covers its REST API and its WebSocket.

## Why Typed Ondo Perps?

- **🎯 Precise Types**: Typed inputs and responses for every call and channel, so a market order with a price fails type checking.
- **✅ Runtime Validation**: Responses and stream updates validated by default, with exact `Decimal` prices, sizes and balances (`float` in streamed candles and the two `history` calls) and `datetime` timestamps.
- **⚡ Async First**: Async HTTP, and one shared WebSocket connection for every channel, with signing and login done for you.
- **📚 Full Surface**: Perps and spot orders, TWAP and stop orders, market data, positions, funding, portfolio, wallet, API keys, builder codes and 29 channels.

## Installation

```bash
pip install typed-ondo-perps
```

## Quickstart

Most market data needs no account, as above. For your account and your orders, set
`ONDO_PERPS_API_KEY` and `ONDO_PERPS_API_SECRET` (see [Authenticated Setup](https://tribulnation.com/typed/ondo_perps/authenticated-setup)):

```python
from typed_ondo_perps import OndoPerps

async with OndoPerps.new() as client:
  balance = await client.margin_account.balance()
  print(balance['availableMargin'])
  for position in await client.positions.list():
    print(position['market'], position['direction'], position['netQuantity'])
```

`OndoPerps.new()` uses production and real funds; `OndoPerps.new(sandbox=True)` uses the sandbox,
with its own accounts and its own `ONDO_PERPS_SANDBOX_*` variables. Orders, fills, stops, TWAPs and
transfers have been tested in the sandbox, not with real funds: start there, then with small orders.

This places a post-only limit order:

```python
from decimal import Decimal
from typed_ondo_perps import OndoPerps

async with OndoPerps.new(sandbox=True) as client:
  order = await client.orders.create({
    'type': 'limit',
    'market': 'XAU-USD.P',
    'side': 'buy',
    'price': Decimal('3500'),
    'size': Decimal('0.01'),
    'postOnly': True,
  })
  print(order['orderId'], order['status'])
```

Streams work with or without an account:

```python
from typed_ondo_perps import OndoPerps

async with OndoPerps.new(public=True) as client:
  async with client.streams.public.top_of_book(['XAU-USD.P']) as stream:
    async for update in stream:
      for book in update['data']:
        print(book['bids'], book['asks'])
```

## How To

- [Fetch Market Data](https://tribulnation.com/typed/ondo_perps/how-to/fetch-market-data)
- [Listen To Live Streams](https://tribulnation.com/typed/ondo_perps/how-to/listen-to-live-streams)
- [Place & Manage Orders](https://tribulnation.com/typed/ondo_perps/how-to/place-and-manage-orders)
- [Fetch Account Data](https://tribulnation.com/typed/ondo_perps/how-to/fetch-account-data)
- [Paginate Through Results](https://tribulnation.com/typed/ondo_perps/how-to/paginate-through-results)
- [Deposit, Withdraw & Transfer](https://tribulnation.com/typed/ondo_perps/how-to/deposit-withdraw-and-transfer)

## Reference

- [Authenticated Setup](https://tribulnation.com/typed/ondo_perps/authenticated-setup)
- [Async Usage](https://tribulnation.com/typed/ondo_perps/reference/async-usage)
- [Error Handling](https://tribulnation.com/typed/ondo_perps/reference/error-handling)
- [Environment Variables](https://tribulnation.com/typed/ondo_perps/reference/env-vars)
- [Limits](https://tribulnation.com/typed/ondo_perps/reference/limits)
- [Timestamps](https://tribulnation.com/typed/ondo_perps/reference/timestamps)

## Design Philosophy

Typed Ondo Perps follows the principles outlined in [this blog post](https://tribulnation.com/blog/clients).

*Details matter. Developer experience matters.*

## License

MIT. See [LICENSE](https://github.com/tribulnation/typed/blob/main/packages/ondo_perps/LICENSE).
