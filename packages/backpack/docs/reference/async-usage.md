# Async Usage

Every call is a coroutine. A client can be used directly, or entered with `async with` so its
connections are closed for you.

## Quick Usage

```python
from typed_backpack import Backpack

client = Backpack.new(public=True)
markets = await client.markets.list()
```

This is fine for scripts and notebooks. The connections stay open until the process exits.

## Context Manager Usage

```python
from typed_backpack import Backpack

async with Backpack.new(public=True) as client:
  markets = await client.markets.list()
  book = await client.markets.depth('SOL_USDC')
# connections and streams closed here
```

Entering the client opens nothing. REST connects on the first request, and the WebSocket on the
first stream.

## Streams

Enter a stream to unsubscribe automatically:

```python
from typed_backpack import Backpack

async with Backpack.new(public=True) as client:
  async with client.streams.public.trade('SOL_USDC') as stream:
    async for trade in stream:
      print(trade)
      break
  # unsubscribed here
```

Or await it and unsubscribe yourself:

```python
from typed_backpack import Backpack

async with Backpack.new(public=True) as client:
  stream = await client.streams.public.trade('SOL_USDC')
  async for trade in stream:
    print(trade)
    break
  await stream.unsubscribe()
```

## Client Groups

You only enter `Backpack` itself. Its groups share the same connections and credentials:

| Group | Covers |
| --- | --- |
| `markets`, `trades`, `futures` | order books, candles, tickers, trades and funding |
| `assets`, `borrow_lend_markets`, `stocks`, `system` | other public data |
| `order`, `position` | orders, fills, positions and funding payments |
| `account`, `capital` | settings, balances, deposits and withdrawals |
| `borrow_lend`, `vaults` | borrowing, lending and vaults |
| `rfq` | requests for quote |
| `streams` | `public` and `private` streams |

## Guidance

- Use one client per account, shared by all your tasks.
- Run independent requests together with `asyncio.gather`:

```python
import asyncio
from typed_backpack import Backpack

async with Backpack.new(public=True) as client:
  sol, btc = await asyncio.gather(
    client.markets.depth('SOL_USDC'),
    client.markets.depth('BTC_USDC'),
  )
```

- Read streams promptly. Messages wait in memory until you read them.
- Pass `validate=False` to a call, or to `Backpack.new`, to skip response validation.
