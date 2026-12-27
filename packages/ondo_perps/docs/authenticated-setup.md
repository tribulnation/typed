# Authenticated Setup

Most market data is public. Everything about an account needs an API key, and so do candles.

| Client | Can do |
| --- | --- |
| `OndoPerps.new(public=True)` | public market data and streams |
| `OndoPerps.new()` | the same, plus what the API key's permissions allow |
| `OndoPerps.new(token=...)` | the calls that refuse API keys, such as creating one |

## API Key

Create a key in the Ondo Perps app, with only the permissions you need:

| Permission | Allows |
| --- | --- |
| any | reading |
| `trade` | placing, amending and cancelling orders |
| `transfer` | moving funds between the account's wallets and, with a key of the main account, between all its subaccounts |

A key belongs to one account. To trade in a subaccount, create a key for it from the main
account.

```bash
# .env
ONDO_PERPS_API_KEY="your_api_key"
ONDO_PERPS_API_SECRET="your_api_secret"
```

```python
from dotenv import load_dotenv
from typed_ondo_perps import OndoPerps

load_dotenv()

async with OndoPerps.new() as client:
  account = await client.account.get()
  print(account['accountID'])
```

Keep both values whole, with their `ondoKeyId_` and `ondoApiSecret_` prefixes. You can also pass them
as `api_key` and `api_secret`. The secret never leaves your machine: it signs each request.

## Wallet Login

A few calls refuse API keys and take the token of a wallet login instead: everything in
`client.api_keys`, adding an address to the address book, and accepting the terms.

To log in, sign a message with your wallet. This example uses `eth-account`:

```python
import os
from eth_account import Account
from eth_account.messages import encode_defunct
from typed_ondo_perps import OndoPerps

wallet = Account.from_key(os.environ['WALLET_PRIVATE_KEY'])

async with OndoPerps.new(public=True) as client:
  challenge = await client.auth.login_challenge(wallet_address=wallet.address, chain_id='1')
  signed = wallet.sign_message(encode_defunct(text=challenge['message']))
  login = await client.auth.complete_login(
    id=challenge['id'], signature='0x' + signed.signature.hex().removeprefix('0x')
  )

async with OndoPerps.new(token=login['token']) as client:
  key = await client.api_keys.create('my-bot', scopes=['trade'])
  print(key['keyId'])  # key['secretKey'] is shown only once: store it
```

The token lasts about a day. It is as powerful as the wallet inside Ondo Perps, so do not store it.
`client.auth.invalidate_jwt()` ends every wallet login of the account, not only this one.

A client can hold both an API key and a token. It uses the token only for the calls that refuse API
keys.

## Sandbox

The sandbox is a separate copy of Ondo Perps, with its own accounts, keys and
`ONDO_PERPS_SANDBOX_*` variables:

```python
from typed_ondo_perps import OndoPerps

async with OndoPerps.new(sandbox=True) as client:
  account = await client.account.get()
```

To fund it, get a deposit address with
`client.wallet.provision_address` and send test USDC to it on Arbitrum Sepolia: 10 USDC arrived within
seconds. `client.sandbox.deposit` was failing in December 2026.

This client's orders, fills, stops, TWAPs and transfers between wallets have been tested in the
sandbox, not with real funds. Amending an order has not: the sandbox does not allow it.
