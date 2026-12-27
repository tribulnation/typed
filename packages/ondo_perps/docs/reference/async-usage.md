# Async Usage

Every call is a coroutine. A client can be used directly, or entered with `async with` so its
connections are closed for you.

## Quick Usage

```python
from typed_ondo_perps import OndoPerps

client = OndoPerps.new(public=True)
markets = await client.markets.list()
```

This is fine for scripts and notebooks. The connections stay open until the process exits.

## Context Manager Usage

```python
from typed_ondo_perps import OndoPerps

async with OndoPerps.new(public=True) as client:
  markets = await client.markets.list()
  book = await client.market_data.depth('XAU-USD.P')
# connections and streams closed here
```

Entering the client opens nothing. REST connects on the first request, and the WebSocket on the first
stream.

## Streams

Enter a stream to unsubscribe automatically:

```python
from typed_ondo_perps import OndoPerps

async with OndoPerps.new(public=True) as client:
  async with client.streams.public.trades(['XAU-USD.P']) as stream:
    async for update in stream:
      print(update['data'])
      break
  # unsubscribed here
```

Or await it and unsubscribe yourself:

```python
from typed_ondo_perps import OndoPerps

async with OndoPerps.new(public=True) as client:
  stream = await client.streams.public.trades(['XAU-USD.P'])
  async for update in stream:
    print(update['data'])
    break
  await stream.unsubscribe()
```

## Client Groups

You only enter `OndoPerps` itself. Its groups share the same connections and credentials:

| Group | Covers |
| --- | --- |
| `markets`, `market_data`, `funding_rate` | markets, prices, books, trades, candles and funding |
| `orders`, `stop_orders`, `twap_orders`, `fills` | perps orders and their fills |
| `positions`, `margin_account`, `portfolio`, `fees` | positions, margin, performance and fees |
| `spot` | spot balances, market data and orders |
| `streams` | live channels |
| `wallet`, `account` | deposits, withdrawals, the address book, the account and its subaccounts |
| `auth`, `api_keys` | wallet logins and API keys |
| `builder_code`, `tool`, `sandbox` | the builder program, server status, and test funds |

## Guidance

- Use one client per account, shared by all your tasks.
- Run independent requests together with `asyncio.gather`:

```python
import asyncio
from typed_ondo_perps import OndoPerps

async with OndoPerps.new(public=True) as client:
  gold, tesla = await asyncio.gather(
    client.market_data.depth('XAU-USD.P'),
    client.market_data.depth('TSLA-USD.P'),
  )
```

- Read streams promptly. Messages wait in memory until you read them.
- Pass `validate=False` to a call, or to `OndoPerps.new`, to skip response validation.
