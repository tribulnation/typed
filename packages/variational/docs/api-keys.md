# API Keys Setup

Every call needs an API key, market data included, except `client.legacy.stats()`.

## Create A Key

Create it in the Omni web app. Keys belong to one environment, and Variational offers them on [testnet](https://omni.testnet.variational.io) first. A key can always read; to place and cancel orders, also give it the `trade` scope.

A key is a pair. The client only needs the private half: it works out the public one.

## Environment Variables

```bash
export VARIATIONAL_TESTNET_PRIVATE_KEY="your_testnet_private_key"
export VARIATIONAL_PRIVATE_KEY="your_mainnet_private_key"
```

The client reads the one of the environment you choose:

```python
from typed_variational import Variational

async with Variational.new(environment='testnet') as client:
  account = await client.account.summary()
```

`environment` is `'mainnet'` unless you say otherwise.

## Direct Usage

```python
from typed_variational import Variational

async with Variational.new(environment='testnet', private_key='your_private_key') as client:
  account = await client.account.summary()
```

## If It Fails

`AuthError` means the key was refused. Its `code` says why:

- `unknown_key`: the key does not exist in this environment, or was created a few seconds ago.
- `timestamp_out_of_window`: your computer's clock is off by more than Variational allows, 5 seconds slow or 1 second fast.
- `insufficient_scope`: the key cannot trade.
