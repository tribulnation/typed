# Listen To Live Streams

`client.streams` has the WebSocket channels, in four groups:

| Group | Covers | Needs an API key |
| --- | --- | --- |
| `public` | perps market data | no |
| `private` | your perps account | yes |
| `spot_public` | spot market data | no |
| `spot_private` | your spot orders and balances | yes |

All streams of a client share one connection. It opens on first use, and logs in if the client has an
API key.

## Market Channels

```python
from typed_ondo_perps import OndoPerps

async with OndoPerps.new(public=True) as client:
  async with client.streams.public.depth_book(['XAU-USD.P'], limit=10) as stream:
    async for update in stream:
      for book in update['data']:
        print(update.get('sequence'), book['market'], book['bids'][:1], book['asks'][:1])
```

Each book is a full snapshot, so replace the previous one. The other channels are `top_of_book`,
`trades`, `candles`, `mark_prices` and `funding_rates`.

An update has its content in `data`, and usually a `sequence`. In market channels, each market counts
its own, and each grouping and depth of a book too. It goes up by one: a jump means you missed an
update, and the same number again is a repeat.

Check the market's name. Most channels refuse a market that does not exist with `BadRequest`, but
`mark_prices` and `funding_rates` accept it, send nothing, and raise `BadRequest` when you close the
stream.

## Account Channels

```python
from typed_ondo_perps import OndoPerps

async with OndoPerps.new() as client:
  async with client.streams.private.orders() as stream:
    async for update in stream:
      for order in update['data']:
        print(order['orderId'], order['status'], order['filledSize'])
```

The others include `fills`, `positions`, `balance`, `order_amends`, `funding_payments`, `deposits`
and `withdrawals`. `orders` and `fills` send only what happens after you subscribe, so read the
starting point with a REST call, such as `client.orders.list()`.

## Several Streams At Once

One client can follow many channels, and one channel in several markets, as long as the messages can
be told apart. A second stream whose messages would mix with an open one raises `RuntimeError`: for
example, two that include the same market, or the candles of one market at two resolutions. Use
another client for it, which has its own connection.

## Reconnecting

Streams do not reconnect on their own. The client keeps the connection alive, but networks fail. Open
streams then raise `NetworkError`. Subscribe again to continue, which opens a new connection:

```python
import asyncio
from typed_ondo_perps import NetworkError, OndoPerps

async with OndoPerps.new() as client:
  while True:
    try:
      async with client.streams.private.fills() as stream:
        async for update in stream:
          for fill in update['data']:
            print(fill['id'], fill['market'], fill['side'], fill['size'], fill['price'])
    except NetworkError:
      await asyncio.sleep(1)
```

Messages sent while you were disconnected are lost. Read orders and fills again over REST after you
subscribe, and use each fill's `id` to skip the ones you already have.

To open and close a stream yourself, see [Async Usage](../reference/async-usage.md#streams).
