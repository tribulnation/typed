# Typed Ondo Perps

> A fully typed, validated async client for the Ondo Perps API.

```python
from typed_ondo_perps import OndoPerps

async with OndoPerps.new(public=True) as client:
  for market in await client.market_data.contracts():
    print(market['market'], market['lastPrice'], market['fundingRate'])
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
`ONDO_PERPS_API_KEY` and `ONDO_PERPS_API_SECRET` (see [Authenticated Setup](authenticated-setup.md)):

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

- [Fetch Market Data](how-to/fetch-market-data.md)
- [Listen To Live Streams](how-to/listen-to-live-streams.md)
- [Place & Manage Orders](how-to/place-and-manage-orders.md)
- [Fetch Account Data](how-to/fetch-account-data.md)
- [Paginate Through Results](how-to/paginate-through-results.md)
- [Deposit, Withdraw & Transfer](how-to/deposit-withdraw-and-transfer.md)

## Reference

- [Authenticated Setup](authenticated-setup.md)
- [Async Usage](reference/async-usage.md)
- [Error Handling](reference/error-handling.md)
- [Environment Variables](reference/env-vars.md)
- [Limits](reference/limits.md)
- [Timestamps](reference/timestamps.md)

## Design Philosophy

Typed Ondo Perps follows the principles outlined in [this blog post](https://tribulnation.com/blog/clients).

*Details matter. Developer experience matters.*
