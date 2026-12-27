# Async Usage

The client can be used in two ways:

- with `async with`, which closes the connections at the end
- constructed directly, for a quick one-off request

## Quick Usage

```python
from typed_gate import Gate

client = Gate.new(public=True)
print(await client.spot.time())
```

Connections open on first use. Nothing closes them here, so keep this for scripts and notebooks.

## Context Manager Usage

```python
from typed_gate import Gate

async with Gate.new(public=True) as client:
  print(await client.spot.tickers(currency_pair='BTC_USDT'))
  print(await client.futures.tickers('usdt'))
```

Enter the client once. Its sections, such as `client.spot` and `client.streams`, share its connections and need no `async with` of their own.

## Connections

A client has one HTTP connection pool, and one WebSocket per product and settlement currency. Each opens on first use, so one that you do not use costs nothing.

## Concurrent Requests

Any number of requests can share a client:

```python
import asyncio

from typed_gate import Gate

async with Gate.new(public=True) as client:
  spot, futures = await asyncio.gather(
    client.spot.tickers(currency_pair='BTC_USDT'),
    client.futures.tickers('usdt', contract='BTC_USDT'),
  )
  print(spot, futures)
```

The client does not limit the rate. [Gate's limits](https://www.gate.com/docs/developers/apiv4/en/#frequency-limit-rule) are per method.

## Streams

With `async with`, the stream unsubscribes at the end of the block:

```python
from typed_gate import Gate

async with Gate.new(public=True) as client:
  async with client.streams.spot.tickers(['BTC_USDT']) as tickers:
    async for message in tickers:
      print(message['result'])
      break
```

Or subscribe with `await`, and unsubscribe yourself:

```python
from typed_gate import Gate

async with Gate.new(public=True) as client:
  tickers = await client.streams.spot.tickers(['BTC_USDT'])
  async for message in tickers:
    print(message['result'])
    break
  await tickers.unsubscribe()
```

Every message is kept until you read it. If your code is slower than the channel, they pile up in memory and you read old data.
