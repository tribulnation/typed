# Async Usage

Typed BingX is async-first and supports two usage styles:

- create a client and call its methods directly
- use `async with`, which closes the connections at the end

## Quick Usage

For a short script, create the client and use it. Connections open on first use:

```python
from typed_bingx import BingX

client = BingX.new(public=True)
print(await client.swap.market.server_time())
```

## Context Manager Usage

Use `async with` for anything longer. Entering `BingX` is the only thing that you do: its HTTP and
WebSocket connections open the first time that you use them, and all of them close when the block
ends. You never enter a section such as `client.swap` yourself.

```python
from typed_bingx import BingX

async with BingX.new(public=True) as client:
  perpetual = await client.swap.market.book_ticker('BTC-USDT')
  spot = await client.spot.market.book_ticker('BTC-USDT')
```

## Streams

With `async with`, a stream unsubscribes when the block ends:

```python
from typed_bingx import BingX

async with BingX.new(public=True) as client:
  async with client.swap.streams.public.mark_price('BTC-USDT') as stream:
    async for message in stream:
      print(message['data'])
```

Or await it, and unsubscribe yourself:

```python
from typed_bingx import BingX

async with BingX.new(public=True) as client:
  stream = await client.swap.streams.public.mark_price('BTC-USDT')
  async for message in stream:
    print(message['data'])
    break
  await stream.unsubscribe()
```

Each product has one connection for its public channels and another for its private ones.

## Concurrent Calls

All sections share one set of credentials, and you can use them at the same time:

```python
import asyncio

from typed_bingx import BingX

async with BingX.new(public=True) as client:
  perpetual, coin_m, spot = await asyncio.gather(
    client.swap.market.depth('BTC-USDT'),
    client.cswap.market.depth('BTC-USD'),
    client.spot.market.depth('BTC-USDT'),
  )
```

The client does not limit how fast you call. See
[Rate Limits](error-handling.md#rate-limits).
