# Async Usage

The client can be used in two ways:

- with `async with`, which closes the connections at the end
- constructed directly, for a quick one-off request

## Quick Usage

```python
from typed_okx import OKX

client = OKX.new(public=True)
print(await client.public.time())
```

Connections open on first use. Nothing closes them here, so keep this for scripts and notebooks.

## Context Manager Usage

```python
from typed_okx import OKX

async with OKX.new(public=True) as client:
  print(await client.market.ticker('BTC-USDT'))
  print(await client.market.books('BTC-USDT'))
```

Enter the client once. Its sections, such as `client.market` and `client.streams`, share its connections and need no `async with` of their own.

## Connections

A client has one HTTP connection pool and up to six WebSocket connections: three for the normal channels, which OKX splits in groups, and three for the [binary interface](../how-to/use-the-binary-interface.md). Each opens on first use, so one that you do not use costs nothing. A WebSocket connection logs in the first time that something on it needs your API key.

## Concurrent Requests

Any number of requests can share a client:

```python
import asyncio

from typed_okx import OKX

async with OKX.new(public=True) as client:
  btc, eth = await asyncio.gather(
    client.market.ticker('BTC-USDT'),
    client.market.ticker('ETH-USDT'),
  )
  print(btc, eth)
```

The client does not limit the rate. OKX's limits are per method, by IP address for public data and by account for private methods. Orders over HTTP and WebSocket count together.

## Streams

With `async with`, the stream unsubscribes at the end of the block:

```python
from typed_okx import OKX

async with OKX.new(public=True) as client:
  async with client.streams.market.tickers('BTC-USDT') as tickers:
    async for message in tickers:
      print(message['data'][0]['last'])
      break
```

Or subscribe with `await`, and unsubscribe yourself:

```python
from typed_okx import OKX

async with OKX.new(public=True) as client:
  tickers = await client.streams.market.tickers('BTC-USDT')
  async for message in tickers:
    print(message['data'][0]['last'])
    break
  await tickers.unsubscribe()
```

Every message is kept until you read it. If your code is slower than the channel, they pile up in memory and you read old data.

## Timeouts

An HTTP request fails with `NetworkError` after 5 seconds without an answer, and a WebSocket request after 10.
