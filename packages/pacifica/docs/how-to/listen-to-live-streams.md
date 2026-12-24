# Listen To Live Streams

`client.streams` subscribes to Pacifica's WebSocket channels. All subscriptions of a client share
one connection, which opens on first use.

## Market Channels

```python
from typed_pacifica import Pacifica

async with Pacifica.new(public=True) as client:
  async with client.streams.orderbook('BTC', agg_level=1) as stream:
    async for book in stream:
      bids, asks = book['l']
      print(book['t'], bids[:1], asks[:1])
```

Each order book message is a full snapshot of the best 10 levels on each side, so replace the
previous one. The other market channels are `bbo`, `trades`, `prices`, `candle` and
`mark_price_candle`.

`trades` and some account channels, such as `account_order_updates`, deliver a list of rows per message:

```python
from typed_pacifica import Pacifica

async with Pacifica.new(public=True) as client:
  async with client.streams.trades('BTC') as stream:
    async for trades in stream:
      for trade in trades:
        print(trade['t'], trade['d'], trade['p'], trade['a'])
```

Field names are Pacifica's own short ones. Your editor shows what each means.

## Account Channels

These need an address and no key, like the account reads. They follow the client's account unless
you pass `account`:

```python
from typed_pacifica import Pacifica

async with Pacifica.new() as client:
  async with client.streams.account_order_updates() as stream:
    async for updates in stream:
      for order in updates:
        print(order['i'], order['s'], order['oe'], order['os'], order['f'])
```

`account_info` and `account_positions` send the current state when you subscribe. The others send
only what changes afterwards, so read the starting point with a REST call, such as
`client.orders.open()`. `account_liquidations` also needs an
[API key](../authenticated-setup.md#api-key) that belongs to the account.

## Several Streams At Once

One connection can carry many streams, as long as their messages can be told apart:

| Channels | One stream per |
| --- | --- |
| `bbo`, `trades`, `orderbook` | market |
| `candle`, `mark_price_candle` | market and interval |
| `account_order_updates`, `account_trades`, `account_transfers`, `account_leverage`, `account_margin`, `account_liquidations`, `account_order_strategy_updates`, `account_twap_order_updates` | account |
| `prices`, `account_info`, `account_positions`, `account_twap_orders` | connection |

For example, one client can follow `BTC` and `ETH` trades together. It cannot follow the `BTC`
book at two values of `agg_level`, or the positions of two accounts, because Pacifica's messages
do not say which one they belong to. A second stream like that raises `RuntimeError`. Use another
client for it, which has its own connection.

## Reconnecting

Streams do not reconnect on their own. The client keeps the connection alive, but Pacifica closes
every connection after 24 hours, and networks fail. Open streams then deliver what had already
arrived and raise `NetworkError`. Subscribe again to continue, which opens a new connection:

```python
import asyncio
from typed_pacifica import NetworkError, Pacifica

async with Pacifica.new() as client:
  while True:
    try:
      async with client.streams.account_positions() as stream:
        async for update in stream:
          for position in update['data']:
            print(position['s'], position['d'], position['a'])
    except NetworkError:
      await asyncio.sleep(1)
```

Messages sent while you were disconnected are lost. Read orders and trades again over REST after
you subscribe. Many messages carry `li`, a sequence number that grows within one market, account
or order: use it to skip updates older than what you read.

If Pacifica sends an error on a channel, that stream raises `ApiError` and ends.

To open and close a stream yourself, see [Async Usage](../reference/async-usage.md#streams).
