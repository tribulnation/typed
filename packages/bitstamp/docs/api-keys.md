# API Keys Setup

Market data and the public streams need no key: use `Bitstamp.new(public=True)`. Everything else needs an API key and its secret.

## Create a Key

Create the key in your Bitstamp account settings.

- Give it only the permissions you need. An application that only reads your account should not be able to trade or withdraw.
- Restrict it to your IP addresses if you can.
- Use a separate key for each application.

## Environment Variables

```bash
export BITSTAMP_API_KEY="your_api_key"
export BITSTAMP_API_SECRET="your_api_secret"
```

`Bitstamp.new()` reads both:

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  balance = await client.account.balances.account_balance('btc')
  print(balance['available'])
```

If one is missing, `Bitstamp.new()` raises `AuthError`. The client does not load `.env` files by itself: see [Environment Variables](reference/env-vars.md).

## Direct Usage

You can also pass the credentials yourself:

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new(
  api_key='your_api_key',
  api_secret='your_api_secret',
) as client:
  ...
```

## Subaccounts

If one key covers several subaccounts, pass the unique ID of the one to act on:

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new(sub_account_id='your_sub_account_id') as client:
  balances = await client.account.balances.account_balances()
```

## Sandbox

`Bitstamp.new(sandbox=True)` uses Bitstamp's test server. It needs its own key, read from `BITSTAMP_SANDBOX_API_KEY` and `BITSTAMP_SANDBOX_API_SECRET`. Streams are not available there.

## If a Call Fails

`AuthError` carries Bitstamp's code in `error.code`:

- `API0001`: the key was not found.
- `API0002`: your IP address is not allowed.
- `API0003`: the key lacks the permission for that call.

Also check the clock of your computer: Bitstamp rejects requests that are more than 150 seconds off. See [Error Handling](reference/error-handling.md) for the other errors.

Never commit a key to git. If one leaks, revoke it.
