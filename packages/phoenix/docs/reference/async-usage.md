# Async Usage

Typed Phoenix is async-first and supports two usage styles:

- construct a client and call methods directly, for quick one-off requests
- use `async with`, for explicit lifecycle management

## Quick Usage

```python
from typed_phoenix import Phoenix

client = Phoenix.new(public=True)
book = await client.exchange.orderbook('SOL')
```

Connections open on first use, so this is enough for a short script. Nothing closes them, though;
prefer `async with` for anything longer.

## Context Manager Usage

```python
from typed_phoenix import Phoenix

async with Phoenix.new(public=True) as client:
  markets = await client.exchange.markets()
  book = await client.exchange.orderbook('SOL')
```

Entering the client is the only thing you do. Every group and every WebSocket opens the first time
it is used, and leaving the block closes what was opened.

## Streams

With `async with`, leaving the block unsubscribes:

```python
from typed_phoenix import Phoenix

async with Phoenix.new(public=True) as client:
  async with client.streams.l2_book('SOL') as books:
    async for book in books:
      print(book['slot'])
      break
```

With `await`, you unsubscribe yourself:

```python
from typed_phoenix import Phoenix

async with Phoenix.new(public=True) as client:
  books = await client.streams.l2_book('SOL')
  async for book in books:
    print(book['slot'])
    break
  await books.unsubscribe()
```

Public channels share one WebSocket. The fills of all markets have a second one, since their
messages look the same as those of one market, and `notifications` a third, logged in.

## Several Calls at Once

```python
import asyncio
from typed_phoenix import Phoenix

async with Phoenix.new(public=True) as client:
  sol, btc = await asyncio.gather(
    client.exchange.orderbook('SOL'),
    client.exchange.orderbook('BTC'),
  )
```

Make a few at a time. Phoenix refused some of 25 sent together, with a `RateLimited`.

## What Is Not Async

The builders of `client.contract` are plain functions: they make no call. Only `contract.views`
does. They take the exchange's configuration as data, so read it once with
`await client.exchange.get()` and reuse it. It changes when a market is listed.

## Guidance

Use direct construction for a quick read. Use `async with` by default: when making more
than one call, opening streams, or wanting predictable cleanup.
