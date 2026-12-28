# Async Usage

Every call is a coroutine. Enter the client with `async with` so its connections are closed for you, or use it directly.

## Quick Usage

```python
from typed_variational import Variational

client = Variational.new(public=True)
stats = await client.legacy.stats()
```

This is fine for scripts and notebooks. The connections stay open until the process exits.

## Context Manager Usage

```python
from typed_variational import Variational

async with Variational.new(public=True) as client:
  stats = await client.legacy.stats()
# connections closed here
```

Entering the client opens nothing: connections open on first use. Enter only the client itself; its groups (`info`, `instruments`, `ticker`, `account`, `orders`, `fills` and `legacy`) are ready as soon as you use them.

## Guidance

- Share one client per account between tasks.
- Run independent requests concurrently with `asyncio.gather`:

```python
import asyncio
from typed_variational import Variational

async with Variational.new(environment='testnet') as client:
  account, positions = await asyncio.gather(
    client.account.summary(),
    client.account.positions(),
  )
```

- Mind the [rate limit](error-handling.md#rate-limits).
- Pass `validate=False` to a call, or to `Variational.new`, to skip response validation. You then get [raw values](timestamps.md).
