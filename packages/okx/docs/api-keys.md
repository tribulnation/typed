# API Keys Setup

Private methods and streams need an API key. For public data, use `OKX.new(public=True)` and skip this page.

## Create A Key

Create the key in the API section of your account, on the OKX site where you registered. A key has three parts, and all three are required:

- the API key
- the secret key
- the passphrase, which you choose when you create the key. It is not your account password, and OKX cannot recover it

Give it only the permissions you need: **Read** for balances and history, **Trade** for orders, transfers and settings, **Withdraw** for withdrawals.

Bind the key to your IP addresses if you can. OKX's hosts also answer over IPv6, so if your machine has it, list that address too: otherwise requests can fail with error `50110`. A key with Trade or Withdraw and no IP address expires after 14 days without use.

## Environment Variables

```bash
export OKX_API_KEY="your_api_key"
export OKX_API_SECRET="your_secret_key"
export OKX_PASSPHRASE="your_passphrase"
```

`OKX.new()` reads them and raises `AuthError` if one is missing.

## Choose Your Site

A key only works on its own site:

```python
from typed_okx import OKX

async with OKX.new(site='eea') as client:
  print(await client.account.config())
```

| You registered on | `site` |
|---|---|
| `www.okx.com` | `'global'` (default) |
| `my.okx.com` | `'eea'` |
| `app.okx.com` (US and Australia) | `'us'` |
| `tr.okx.com` | `'tr'` |

## Demo Trading

Demo trading has its own keys, created from the demo trading page of the website. A production key does not work there.

```python
from typed_okx import OKX

async with OKX.new(site='eea', demo=True) as client:
  print(await client.account.balance())
```

## Direct Usage

You can also pass the credentials directly:

```python
from typed_okx import OKX

async with OKX.new(
  api_key='your_api_key',
  api_secret='your_secret_key',
  passphrase='your_passphrase',
) as client:
  print(await client.account.balance())
```

If a request is refused, see [Error Handling](reference/error-handling.md).
