# Async Usage

Every call is async. There are two ways to use the client:

- create it and call its methods, for a quick request
- open it with `async with`, which closes its connections at the end

## Quick Usage

```python
from typed_bitstamp import Bitstamp

client = Bitstamp.new(public=True)
ticker = await client.market.ticker('btcusd')
```

The connection opens on the first call. Nothing closes it for you, so use this only in short scripts and notebooks.

## Context Manager Usage

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new(public=True) as client:
  ticker = await client.market.ticker('btcusd')
  book = await client.market.order_book('btcusd')
```

Entering the client connects to nothing yet. HTTP and the WebSocket each connect on first use, and both close at the end of the block.

## One Client for Everything

`client.market`, `client.orders`, `client.derivatives`, `client.streams` and the other sections share the connections of the client. Enter only the top-level client, never a section.

## Concurrent Requests

One client can send many requests at once:

```python
import asyncio
from typed_bitstamp import Bitstamp

async with Bitstamp.new(public=True) as client:
  btc, eth = await asyncio.gather(
    client.market.ticker('btcusd'),
    client.market.ticker('ethusd'),
  )
```

The client does not limit its own rate. Bitstamp allows 400 requests per second and 10,000 per 10 minutes.

## Streams

With `async with`, the subscription ends with the block:

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new(public=True) as client:
  async with client.streams.public.live_trades('btcusd') as trades:
    async for message in trades:
      print(message['data']['price'], message['data']['amount'])
```

With `await`, you end it yourself:

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new(public=True) as client:
  trades = await client.streams.public.live_trades('btcusd')
  try:
    async for message in trades:
      print(message['data']['price'], message['data']['amount'])
  finally:
    await trades.unsubscribe()
```

All the streams of a client share one WebSocket connection. One client cannot subscribe twice to the same channel at the same time: that raises `RuntimeError`.

### Reconnecting

If the connection drops, every open stream raises `NetworkError`. The client does not subscribe again by itself, but the next subscription opens a new connection:

```python
import asyncio
from typed_bitstamp import Bitstamp, NetworkError

async with Bitstamp.new(public=True) as client:
  while True:
    try:
      async with client.streams.public.order_book('btcusd') as books:
        async for message in books:
          print(message['data']['bids'][0])
    except NetworkError:
      await asyncio.sleep(1)
```

Messages sent while you were disconnected are lost. After reconnecting to a private channel, read your orders and balances again over HTTP.

## Guidance

- Use `async with` by default, and always for streams.
- Create one client and share it, rather than one per request.
