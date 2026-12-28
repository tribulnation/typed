# Listen To Live Streams

`client.streams` has two groups, `public` and `private`. All streams of a client share one
connection, which opens on first use.

## Market Streams

```python
from typed_backpack import Backpack

async with Backpack.new(public=True) as client:
  async with client.streams.public.book_ticker('SOL_USDC_PERP') as stream:
    async for quote in stream:
      print(quote['b'], quote['a'])
```

Field names are Backpack's own short ones. Your editor shows what each means.

## Order Book

`depth` sends only what changed. Subscribe first, then start from a snapshot, and drop the changes
that it already has:

```python
from typed_backpack import Backpack

async with Backpack.new(public=True) as client:
  async with client.streams.public.depth('SOL_USDC_PERP') as stream:
    book = await client.markets.depth('SOL_USDC_PERP')
    last = int(book['lastUpdateId'])
    async for update in stream:
      if update['u'] > last:
        if update['U'] > last + 1:
          break  # missed one: get a new snapshot
        print(update['b'], update['a'])
        last = update['u']
```

Each change gives the new quantity at a price, and a quantity of 0 removes it. `interval='200ms'`,
`'600ms'` or `'1000ms'` groups the changes, to receive less.

## Account Streams

These need an [API key](../api-keys.md):

```python
from typed_backpack import Backpack

async with Backpack.new() as client:
  async with client.streams.private.order_update() as stream:
    async for update in stream:
      print(update['e'], update['s'], update['X'], update['z'])
```

Pass a symbol to follow one market. `position_update` starts with your open positions, without `e`.
The others send only what changes afterwards, so read the starting point with a call, such as
`client.order.open_orders()`.

## Reconnecting

Streams do not reconnect on their own. When the connection drops they raise `NetworkError`, and the
next subscription opens a new one:

```python
import asyncio
from typed_backpack import Backpack, NetworkError

async with Backpack.new() as client:
  while True:
    try:
      async with client.streams.private.position_update() as stream:
        async for position in stream:
          print(position['s'], position.get('q'))
    except NetworkError:
      await asyncio.sleep(1)
```

Messages sent while you were disconnected are lost. Read orders and fills again after you subscribe.
