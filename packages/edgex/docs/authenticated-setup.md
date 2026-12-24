# Authenticated Setup

Market data needs no keys. Private calls carry an **API key, secret and passphrase**. Some
calls are also signed with a private key: orders with the **signer key**, transfers and
withdrawals with your **wallet key**.

## What Each Call Needs

| You want to | You need |
| --- | --- |
| Read market data, public streams | nothing (`public=True`) |
| Read the account, cancel orders, set leverage, stream the account | account id, API key, secret, passphrase |
| Place, amend and chase orders, switch margin mode | the above and the signer key |
| Transfer and withdraw | account id, API key, secret, passphrase and the wallet key |

## Get The Credentials

1. Stake at least 1,000 EDGE from your **Spot** account on edgeX's
   [API page](https://pro.edgex.exchange/en-US/edgex-api). Until you do, edgeX does not let you
   create an API key. Market data needs no stake.
2. Log in to edgeX, click your profile icon and open **API Management**.
3. Open the **Perps V2** tab. In the **SDK Signer** column, click **Detail**.
4. Copy the API key, API secret, API passphrase and private key. That private key is the
   signer key. edgeX shows them only once.

The wallet key is not on that page: it is the private key of the wallet that owns the edgeX
account. It controls your funds, so set it only in a program that transfers or withdraws. The
client does not load it when it is built: each transfer or withdrawal reads
`EDGEX_WALLET_PRIVATE_KEY`, signs and does not keep it.

## Environment Variables

```bash
# .env
EDGEX_ACCOUNT_ID="your_account_id"
EDGEX_API_KEY="your_api_key"
EDGEX_API_SECRET="your_api_secret"
EDGEX_PASSPHRASE="your_passphrase"
# to place, amend and chase orders, and switch margin mode
EDGEX_SIGNER_PRIVATE_KEY="0x..."
# only to transfer and withdraw
EDGEX_WALLET_PRIVATE_KEY="0x..."
```

```python
from dotenv import load_dotenv
from typed_edgex import EdgeX

load_dotenv()

async with EdgeX.new() as client:
  account = await client.account.info()
  print(account['id'], account['status'])
```

`EDGEX_ACCOUNT_ID` is the account the API key belongs to. Calls use it unless you pass another
`account_id`.

Arguments override the environment:

```python
from typed_edgex import EdgeX

client = EdgeX.new(
  account_id='your_account_id',
  api_key='your_api_key',
  api_secret='your_api_secret',
  passphrase='your_passphrase',
  signer_private_key='0x...',
)
```

If you pass `api_key`, `EDGEX_SIGNER_PRIVATE_KEY` is not read: the variable may belong to
another account. Pass `signer_private_key` as well, or the client has no signer key.

## Public Access

```python
from typed_edgex import EdgeX

async with EdgeX.new(public=True) as client:
  [btc] = await client.quote.ticker('30000001')
```

With `public=True` no environment variable is read.

## When Something Is Missing

`EdgeX.new()` raises `AuthError` if one of the four required values is missing or a private key
it loads is malformed. A call that needs a key you did not set raises `AuthError` too, before
anything is sent, and so does a transfer or withdrawal when `EDGEX_WALLET_PRIVATE_KEY` is
malformed.
