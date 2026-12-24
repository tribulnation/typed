# Listen To Live Streams

`client.swap`, `client.cswap` and `client.spot` each have `streams.public` for market data and
`streams.private` for your account's events.

## Market Data

No credentials needed:

```python
from typed_bingx import BingX

async with BingX.new(public=True) as client:
  async with client.swap.streams.public.book_ticker('BTC-USDT') as stream:
    async for message in stream:
      print(message['data']['b'], message['data']['a'])  # best bid and ask
```

| Channel | What it sends |
|---|---|
| `book_ticker` | Best bid and ask |
| `depth` | The top of the order book, whole in each message |
| `incr_depth` | The order book, and then its changes. Not on Coin-M |
| `trade` | Trades |
| `kline` | The current candle |
| `ticker` | Statistics of the last 24 hours |
| `last_price` | Last price |
| `mark_price` | Mark price. Not on spot |

- Spot candles have other intervals than over HTTP, such as `1min` and `60min`.
- With `incr_depth`, the client does not check for missing messages. Compare `lastUpdateId`
  yourself. After a gap or a lost connection, subscribe again and start from the first message.
- With `demo=True`, `book_ticker` of USDT-M perpetuals never sends anything. This is BingX's side.
  Use `depth`:

```python
from typed_bingx import BingX

async with BingX.new(demo=True) as client:
  async with client.swap.streams.public.depth('BTC-USDT', level=5, interval='500ms') as stream:
    async for message in stream:
      print(message['data']['bids'][0], message['data']['asks'][0])
```

## Your Account's Events

These need an API key. See [API Keys Setup](../api-keys.md). BingX opens them with a listen key,
which the client creates and extends for you.

```python
from typed_bingx import BingX

async with BingX.new(demo=True) as client:
  async with client.swap.streams.private.orders() as stream:
    async for event in stream:
      order = event['o']
      if event['e'] == 'TRADE_UPDATE':
        print('Fill:', order['i'], order['z'], order['ap'])
      else:
        print('Order:', order['i'], order['X'])
```

A fill comes twice: as a `TRADE_UPDATE`, and as a change of its order. Do not add both.

- `orders`: changes of your orders, on the three products
- `account`: changes of your balances, and of your positions on perpetuals
- `account_config`: leverage and margin mode, on perpetuals
- `restrictions`: notices that BingX restricted your account, on USDT-M perpetuals

Limit and market orders of USDT-M perpetuals, and the changes of balances that they cause, were
received on demo trading. The events of spot limit orders, and the changes of balances that they
cause, were received on a real account. The types of the other events follow BingX's documentation, and have not
been checked against a real account.

## Without A Context Manager

Await the stream, and unsubscribe when you are done:

```python
from typed_bingx import BingX

async with BingX.new(public=True) as client:
  stream = await client.spot.streams.public.trade('BTC-USDT')
  async for message in stream:
    print(message['data'])
    break
  await stream.unsubscribe()
```

## Lost Connections

If a connection drops, or its listen key expires, every stream on it raises `NetworkError`. The
client does not subscribe again by itself:

```python
import asyncio

from typed_bingx import BingX, NetworkError

async with BingX.new(demo=True) as client:
  while True:
    try:
      async with client.swap.streams.private.orders() as stream:
        # You may have missed events, so read the current state first.
        print(await client.swap.trade.open_orders())
        async for event in stream:
          print(event)
    except NetworkError:
      await asyncio.sleep(1)
```

## Limits

- A client can subscribe to the same channel only once at a time. A second time raises
  `RuntimeError`.
- BingX allows 200 channels per connection and asks for at most 10 subscriptions per second. The
  public channels of a product share one connection, and its private ones another.
