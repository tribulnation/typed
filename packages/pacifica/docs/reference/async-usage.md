# Async Usage

Every call is a coroutine. A client can be used directly, or entered with `async with` so its
connections are closed for you.

## Quick Usage

```python
from typed_pacifica import Pacifica

client = Pacifica.new(public=True)
markets = await client.markets.info()
```

This is fine for scripts and notebooks. The connections stay open until the process exits.

## Context Manager Usage

```python
from typed_pacifica import Pacifica

async with Pacifica.new(public=True) as client:
  markets = await client.markets.info()
  book = await client.markets.orderbook('BTC')
# connections and streams closed here
```

Entering the client opens nothing. REST connects on the first request, and the WebSocket on the first
stream or WebSocket order.

## Streams

Enter a stream to unsubscribe automatically:

```python
from typed_pacifica import Pacifica

async with Pacifica.new(public=True) as client:
  async with client.streams.trades('BTC') as stream:
    async for trades in stream:
      print(trades)
      break
  # unsubscribed here
```

Or await it and unsubscribe yourself:

```python
from typed_pacifica import Pacifica

async with Pacifica.new(public=True) as client:
  stream = await client.streams.trades('BTC')
  async for trades in stream:
    print(trades)
    break
  await stream.unsubscribe()
```

## Client Groups

You only enter `Pacifica` itself. Its groups share the same connections and credentials:

| Group | Covers |
| --- | --- |
| `markets` | markets, prices, books, trades, candles and funding |
| `account` | balances, positions, history, leverage, settings and withdrawals |
| `orders`, `trading_ws` | orders over REST, and over the WebSocket |
| `order_strategies` | OCO, conditional, trailing stop, chase, swarm and TWAP strategies |
| `twap`, `print` | TWAP orders and Print orders |
| `streams` | live channels |
| `spot`, `vaults`, `subaccounts` | spot assets and their bridge, vaults, subaccounts |
| `agent_keys`, `api_config_keys`, `two_factor` | keys and withdrawal security |
| `builder`, `notifications` | the builder program and push notifications |

## Guidance

- Use one client per account, shared by all your tasks.
- Run independent requests together with `asyncio.gather`:

```python
import asyncio
from typed_pacifica import Pacifica

async with Pacifica.new(public=True) as client:
  btc, eth = await asyncio.gather(
    client.markets.orderbook('BTC'),
    client.markets.orderbook('ETH'),
  )
```

- Read streams promptly. Messages wait in memory until you read them.
- Pass `validate=False` to a call, or to `Pacifica.new`, to skip response validation.
