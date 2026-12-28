# Async Usage

Typed GMX is async-first and supports two usage styles:

- construct a client and call methods directly, for quick one-off requests
- use `async with`, for explicit lifecycle management

## Quick Usage

```python
from typed_gmx import GMX

client = GMX.new(public=True)
tickers = await client.api.markets.tickers()
```

Every transport opens on its first use, so plain construction is enough for a short script. Nothing
closes the connections, though: prefer `async with` for anything longer.

## Context Manager Usage

```python
from typed_gmx import GMX

async with GMX.new(public=True) as client:
  markets = await client.api.markets.list()
  prices = await client.oracle.tickers()
```

Entering the root client is the only thing you do. Every surface underneath (`api`, `oracle`,
`indexer`, `contracts`, `streams`) connects the first time it is used, and leaving the block closes
whatever was opened. You never enter a surface yourself.

`client.sign` and `client.sign_approval` are not async: they are local, and need no connection.

## Streams

Each stream method supports two styles.

With `async with`, leaving the block unsubscribes:

```python
from typed_gmx import GMX

async with GMX.new(public=True) as client:
  async with client.streams.prices() as frames:
    async for frame in frames:
      print(frame['serverTs'], len(frame['data']))
```

With `await`, you unsubscribe yourself:

```python
from typed_gmx import GMX

async with GMX.new(public=True) as client:
  frames = await client.streams.prices()
  async for frame in frames:
    print(frame['serverTs'], len(frame['data']))
    break
  await frames.unsubscribe()
```

All of a client's streams share one WebSocket. GMX closes it after 12 to 18 minutes: see
[Reconnect](../how-to/listen-to-live-streams.md#reconnect).

## Several Surfaces at Once

The surfaces are independent services, so their calls run concurrently:

```python
import asyncio
from typed_gmx import GMX

async with GMX.new(public=True) as client:
  tickers, prices, status = await asyncio.gather(
    client.api.markets.tickers(),
    client.oracle.tickers(),
    client.indexer.resolvers.squid_status(),
  )
```

One client serves one chain. To work on two, build two clients and enter both:

```python
from typed_gmx import GMX

async with GMX.new(public=True) as arbitrum, GMX.new(chain='avalanche', public=True) as avalanche:
  arbitrum_markets = await arbitrum.api.markets.list()
  avalanche_markets = await avalanche.api.markets.list()
```

## Guidance

Use direct construction for a quick read. Use `async with` by default: when making more than one
call, opening streams, or wanting predictable cleanup.
