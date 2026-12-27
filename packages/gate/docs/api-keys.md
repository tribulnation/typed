# API Keys Setup

Private methods and streams need an API key. For public data, use `Gate.new(public=True)` and skip this page.

## Create A Key

Create a **v4** key in the API management section of your Gate account. It has two parts, and both are required: the API key and the secret.

Give it only the permissions you need. They are set per product (spot, futures, wallet, withdrawals and so on), as read only or read and write.

Bind the key to your IP addresses if you can.

The key form of Gate's EU site [has no futures permission](reference/products-and-coverage.md#gates-eu-site).

## Environment Variables

```bash
export GATE_API_KEY="your_api_key"
export GATE_API_SECRET="your_api_secret"
```

`Gate.new()` reads them and raises `AuthError` if one is missing.

## Testnet

The testnet has its own account and keys. A normal key does not work there:

```python
from typed_gate import Gate

async with Gate.new(testnet=True) as client:
  print(await client.futures.accounts('usdt'))
```

It only has some of the products: see [Products & Coverage](reference/products-and-coverage.md#testnet). On 2026-12-27, the key form of Gate's EU site showed no testnet keys.

Calls that need a key have never run on a real or test account: see [What Was Tested Live](reference/products-and-coverage.md#what-was-tested-live).

## Direct Usage

You can also pass the credentials directly:

```python
from typed_gate import Gate

async with Gate.new(
  api_key='your_api_key', api_secret='your_api_secret'
) as client:
  print(await client.spot.accounts())
```

If a request is refused, see [Error Handling](reference/error-handling.md).
