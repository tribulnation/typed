# Listen To Live Streams

`client.streams` has Gate's WebSocket channels, grouped by product. Connections open, log in and stay alive on their own. Each message has the channel in `channel`, and what is new in `result`. The private channels of `client.streams.crossex` have it in `payload` instead. Prediction markets are there too, as `prediction_orders`, `prediction_trades` and `prediction_positions`.

## Tickers And Trades

```python
from typed_gate import Gate

async with Gate.new(public=True) as client:
  async with client.streams.spot.trades(['BTC_USDT', 'ETH_USDT']) as trades:
    async for message in trades:
      print(message['result'])
```

Futures channels also take the settlement currency:

```python
from typed_gate import Gate

async with Gate.new(public=True) as client:
  async with client.streams.futures.tickers(['BTC_USDT'], settle='usdt') as tickers:
    async for message in tickers:
      for ticker in message['result']:
        print(ticker['contract'], ticker['last'], ticker['funding_rate'])
```

As over HTTP, [futures sizes are in contracts](fetch-market-data.md#perpetual-futures).

## Order Books

| Channel | Content |
|---|---|
| `book_ticker` | Best bid and ask |
| `order_book` | The first levels, whole every time |
| `order_book_update` | Changes, every 20 or 100 ms |
| `obu` | 50 or 400 levels: a snapshot, then changes |
| `rpi_order_book`, `rpi_obu` | The same with Retail Price Improvement (RPI) orders. `rpi_obu` needs Gate's permission for spot |

With `obu` and `order_book_update` you keep the book yourself. Sizes are the new total of a level, not a change, and a size of 0 removes it. `U` of each message must be one more than the `u` of the one before: the client does not check it.

- **`obu`**: the first message is the whole book. If a message is missing, subscribe again.
- **`order_book_update`** only sends changes, so you need a book to start from:
  1. Subscribe, and keep the messages.
  2. Get the book over HTTP with `order_book(..., with_id=True)`, and the same number of levels.
  3. Skip the messages whose `u` is not above the `id` of that book. The first one to apply has `U` at or below `id + 1`. If it is higher, get the book again.
  4. If a message is missing later, get the book again.

In both, a message with `full` set to `True` replaces the whole book.

## Your Orders And Fills

```python
from typed_gate import Gate

async with Gate.new() as client:
  async with client.streams.spot.orders_v2(['!all']) as orders:
    async for message in orders:
      print(message['result'])
```

`!all` follows every market. Most private futures channels also need your user identifier, `user_id`, which `client.account.detail()` gives.

There is no initial snapshot: read the open orders over HTTP after subscribing.

## Several Streams At Once

```python
import asyncio

from typed_gate import Gate


async def spot(client: Gate):
  async with client.streams.spot.tickers(['BTC_USDT']) as tickers:
    async for message in tickers:
      print('spot', message['result'])


async def futures(client: Gate):
  async with client.streams.futures.tickers(['BTC_USDT'], settle='usdt') as tickers:
    async for message in tickers:
      print('futures', message['result'])


async with Gate.new(public=True) as client:
  await asyncio.gather(spot(client), futures(client))
```

Each product has its own connection. Two streams of one channel cannot overlap in one client: if both include `BTC_USDT`, the second one raises `RuntimeError`. Use one stream with all the markets. A private stream of one market can also receive rows of another one, if Gate sends them together, so check the market of each row.

## Reconnect

When a connection drops, its streams raise `NetworkError`. Subscriptions are not restored, so subscribe again:

```python
import asyncio

from typed_gate import Gate, NetworkError

async with Gate.new(public=True) as client:
  while True:
    try:
      async with client.streams.spot.tickers(['BTC_USDT']) as tickers:
        async for message in tickers:
          print(message['result'])
    except NetworkError:
      await asyncio.sleep(1)
```

Messages sent in between are lost. For private channels, read the current orders or balances again after reconnecting.

## Not Tested Live

**No private channel has ever run on a real or test account**, only against a simulated Gate server.

Public channels ran on the live exchange. No message was received from these:

- `streams.options`: `trades`, `ul_trades`, `mark_prices`, `contracts` and `settlements`
- `streams.delivery.obu`, `streams.tradfi.cfd.candlesticks`, `streams.futures.adl_warning` and `streams.spot.rpi_obu`

All of these follow Gate's documentation. If a message does not match its type, the stream raises `ValidationError`. Pass `validate=False` to receive it as sent.
