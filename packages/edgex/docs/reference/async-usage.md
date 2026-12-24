# Async Usage

Every call is a coroutine. Enter the client with `async with` so its connections are closed for
you, or use it directly.

## Context Manager Usage

```python
from typed_edgex import EdgeX

async with EdgeX.new(public=True) as client:
  metadata = await client.meta.metadata()
  [btc] = await client.quote.ticker('30000001')
# connection pool and every open stream closed here
```

Entering the client opens nothing: connections open on first use.

## Quick Usage

```python
from typed_edgex import EdgeX

client = EdgeX.new(public=True)
[btc] = await client.quote.ticker('30000001')
```

This is fine for scripts and notebooks. The connection pool stays open until the process exits.

## Streams

Enter a stream to unsubscribe automatically:

```python
from typed_edgex import EdgeX

async with EdgeX.new(public=True) as client:
  async with client.streams.trades('30000001') as stream:
    async for message in stream:
      print(message['data'])
      break
  # unsubscribed here
```

Or await it and unsubscribe yourself:

```python
from typed_edgex import EdgeX

async with EdgeX.new(public=True) as client:
  stream = await client.streams.trades('30000001')
  async for message in stream:
    print(message['data'])
    break
  await stream.unsubscribe()
```

Public streams share one connection. The account stream has its own, closed when you leave the
stream.

## Composite Client

`EdgeX` groups its calls as attributes: `meta`, `quote`, `funding`, `account`, `order`,
`transfer`, `asset` and `streams`. Enter only the client itself: each group is ready as soon as
you use it.

## Guidance

- Prefer one `EdgeX` client per account, shared across tasks.
- Run independent requests concurrently with `asyncio.gather`:

```python
import asyncio
from typed_edgex import EdgeX

async with EdgeX.new(public=True) as client:
  [btc], [eth] = await asyncio.gather(
    client.quote.ticker('30000001'),
    client.quote.ticker('30000002'),
  )
```

- Pass `validate=False` to any call, or to `EdgeX.new`, to skip response validation on a hot
  path. You then get edgeX's raw values: numbers and timestamps as text.
