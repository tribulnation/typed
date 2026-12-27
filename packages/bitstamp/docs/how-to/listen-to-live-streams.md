# Listen To Live Streams

Live data over WebSocket. The connection opens with the first subscription, and all channels
share it. Streams are not available with `sandbox=True`.

On a real account, Bitstamp accepted the subscription to every private channel, but we have not
seen a message on any. Their message types come mostly from an open-source client, not from
Bitstamp's documentation.

## Public Channels

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new(public=True) as client:
  async with client.streams.public.order_book('btcusd') as stream:
    async for message in stream:
      book = message['data']
      print(book['microtimestamp'], book['bids'][0], book['asks'][0])
```

Leaving the `async with` block unsubscribes. No credentials needed.

| `client.streams.public` | What it sends |
|---|---|
| `order_book` | The best 100 price levels of each side. Each message replaces the last |
| `detail_order_book` | The best 100 orders of each side, with their IDs. Each message replaces the last |
| `diff_order_book` | Only the price levels that changed |
| `live_trades` | Trades |
| `live_orders` | Every order that enters, changes or leaves the book |
| `funding_rate` | Funding rate, mark price and index price of a perpetual |
| `announcements` | News about tokenized securities. It takes no market. We have not seen a message on it, and its message type also comes from an open-source client |

The others take a market such as `btcusd` or `btcusd-perp`. An unknown market raises no error
and stays silent, so check the name with `client.market.markets()`.

`diff_order_book` does not start with a snapshot. Subscribe, take one from
`client.market.order_book`, and apply only the messages with a later `microtimestamp`.
A book kept this way can hold levels that no longer exist, so prefer `order_book` if 100 levels
are enough.

## Private Channels

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  async with client.streams.private.my_orders('btcusd') as stream:
    async for message in stream:
      order = message['data']
      print(message['event'], order['id'], order['amount_str'])
```

Needs credentials, see [API Keys Setup](../api-keys.md). The client gets the token for each
subscription.

| `client.streams.private` | What it sends |
|---|---|
| `my_orders` | Changes of your orders in one market. `amount_str` is what is left to execute |
| `my_trades` | Your trades in one market |
| `live_order_trades` | The same trades, with what is left of each order |
| `live_trades` | Matches between two of your own orders |
| `my_liquidations` | Margin and liquidation alerts of your positions |
| `my_settlements` | Settlements of your positions |
| `my_token_settlements` | Settlements of tokenized securities |

The last three take no market.

## Several Channels At Once

```python
import asyncio
from typed_bitstamp import Bitstamp

async with Bitstamp.new(public=True) as client:
  async def trades():
    async with client.streams.public.live_trades('btcusd') as stream:
      async for message in stream:
        print('trade', message['data']['price_str'], message['data']['amount_str'])

  async def funding():
    async with client.streams.public.funding_rate('btcusd-perp') as stream:
      async for message in stream:
        print('funding', message['data']['funding_rate'], message['data']['mark_price'])

  await asyncio.gather(trades(), funding())
```

One client cannot hold the same channel twice at once: it raises `RuntimeError`.

## Reconnect

If the connection drops, every open stream raises `NetworkError`. Subscribe again to
reconnect. The client does not do it for you.

```python
import asyncio
from typed_bitstamp import Bitstamp
from typed_bitstamp.core.exc import NetworkError

async with Bitstamp.new(public=True) as client:
  while True:
    try:
      async with client.streams.public.order_book('btcusd') as stream:
        async for message in stream:
          print(message['data']['bids'][0])
    except NetworkError:
      await asyncio.sleep(1)
```

Messages sent while you were disconnected are lost. For your orders, ask for them:

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  events = await client.orders.account_order_data(
    market='BTC/USD',
    order_source='orderbook',
    since_id='019f4ac8-1234-abcd-af00-3e9012000020',
  )
  for event in events:
    print(event['event'], event['data']['id'], event['data']['amount_str'])
```

`since_id` is the `event_id` of the last message you received, which comes back too. Note that
`market` is `BTC/USD` here, not `btcusd`. Stop orders have their own events, under
`order_source='stop_order'`. An event can take a moment to appear: we have seen an order missing in
the second it was placed. For the current state of one order, use `order_status`.
