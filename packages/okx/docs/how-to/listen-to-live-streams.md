# Listen To Live Streams

`client.streams` has OKX's WebSocket channels. Connections open, log in and stay alive on their own. Each message has the subscription in `arg` and a list in `data`.

## Trades

```python
from typed_okx import OKX

async with OKX.new(public=True) as client:
  async with client.streams.market.trades('BTC-USDT') as trades:
    async for message in trades:
      for trade in message['data']:
        print(trade['ts'], trade['side'], trade['px'], trade['sz'])
```

Tickers, candles, mark prices, funding rates and other public channels work the same way, under `streams.market` and `streams.public`.

## Order Book

```python
from typed_okx import OKX

async with OKX.new(public=True) as client:
  async with client.streams.market.books('books5', inst_id='BTC-USDT') as books:
    async for message in books:
      book = message['data'][0]
      print(book['bids'][0], book['asks'][0])
```

| Channel | Content |
|---|---|
| `bbo-tbt` | Best bid and ask, every 10 ms |
| `books5` | 5 levels, every 100 ms |
| `books` | 400 levels: a snapshot, then changes every 100 ms |
| `books-rpi` | Like `books`, with Retail Price Improvement (RPI) orders |
| `bbo-rpi-tbt` | Like `bbo-tbt`, with only RPI orders |

With `books` and `books-rpi` you keep the book yourself: `action` is `snapshot` or `update`, and a level with size 0 is removed. The client does not check the sequence. Each message's `prevSeqId` must equal the `seqId` of the one before; if not, subscribe again.

## Your Orders And Fills

```python
from typed_okx import OKX

async with OKX.new() as client:
  async with client.streams.trade.orders('ANY') as orders:
    async for message in orders:
      for order in message['data']:
        print(order['ordId'], order['state'], order['accFillSz'])
        if order['tradeId'] != '':
          print('filled', order['fillSz'], 'at', order['fillPx'])
```

This needs [an API key](../api-keys.md). There is no initial snapshot: read the open orders with `client.trade.orders_pending`. Algo orders have their own channels, under `streams.trade.algo`.

## Your Balances And Positions

```python
from typed_okx import OKX

async with OKX.new() as client:
  async with client.streams.account.balance_and_position() as updates:
    async for message in updates:
      for update in message['data']:
        print(update['eventType'], update['balData'], update['posData'])
```

It starts with a snapshot. `streams.account.balance` and `streams.account.positions` give more detail, and `streams.funding` follows deposits and withdrawals.

## Spreads, Blocks And Bots

```python
from typed_okx import OKX

async with OKX.new(public=True) as client:
  async with client.streams.spread.tickers('BTC-USDT_BTC-USDT-SWAP') as tickers:
    async for message in tickers:
      print(message['data'][0]['bidPx'], message['data'][0]['askPx'])
```

- `streams.spread` also has books, candles and public trades, and your orders and trades. With `sprd-books-l2-tbt` you keep the book yourself, as with `books`.
- `streams.block` has block tickers and public trades, 15 minutes late, and your RFQs, quotes and trades.
- `streams.trading_bot` follows your grid bots and recurring buys. For grids, choose one with `algo_id`: the EEA site does not support `inst_id`, and subscribing with it raises `ApiError`.
- `streams.copy_trading.lead_notification` tells a lead trader when leading fails.

## Several Streams At Once

```python
import asyncio

from typed_okx import OKX


async def listen(client: OKX, inst_id: str):
  async with client.streams.market.tickers(inst_id) as tickers:
    async for message in tickers:
      print(inst_id, message['data'][0]['last'])


async with OKX.new(public=True) as client:
  await asyncio.gather(listen(client, 'BTC-USDT'), listen(client, 'ETH-USDT'))
```

They share a connection. The same subscription cannot be open twice in one client: the second one raises `RuntimeError`.

## Reconnect

When a connection drops, its streams raise `NetworkError`. Subscriptions are not restored, so subscribe again:

```python
import asyncio

from typed_okx import OKX, NetworkError

async with OKX.new(public=True) as client:
  while True:
    try:
      async with client.streams.market.tickers('BTC-USDT') as tickers:
        async for message in tickers:
          print(message['data'][0]['last'])
    except NetworkError:
      await asyncio.sleep(1)
```

Messages sent in between are lost. For private channels, read the current orders or balances again after reconnecting.

## Fee Tiers

Some channels need an API key and a trading fee tier. Without it, subscribing raises `AuthError` with code `64003`:

| Stream | Tier |
|---|---|
| `streams.market.books_tbt` | VIP4 |
| `streams.trade.fills` (Global site only) | VIP4 |
| `streams.public.economic_calendar` (not in demo) | VIP1 |

`streams.sbe` has its own tiers: see [Use The Binary Interface](use-the-binary-interface.md#streams).

## Not Tested Live

No message was received from the three streams above, nor from these, which only send something when it happens:

- `streams.account.liquidation_warning` and `streams.public.adl_warning`
- `streams.funding.deposits` and `streams.funding.withdrawals`
- `streams.market.call_auction_details`
- `streams.block.rfqs`, `streams.block.quotes` and `streams.block.trades`
- `streams.spread.orders` and `streams.spread.trades`
- `streams.copy_trading.lead_notification`

The positions in `streams.account.positions`, and the bots in `streams.trading_bot`, were not confirmed either. These messages follow OKX's documentation. If one does not match, the stream raises `ValidationError`. Pass `validate=False` to receive it as sent.
