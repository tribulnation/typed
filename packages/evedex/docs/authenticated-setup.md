# Authenticated Setup

EVEDEX accounts are Ethereum wallets. The client supports owner-key, API-key and delegated trading modes:

| Credential | Variable (production) | Unlocks |
| --- | --- | --- |
| Wallet private key | `EVEDEX_PRIVATE_KEY` | Everything: account reads, trading, private streams, the Auth service |
| API key | `EVEDEX_API_KEY` | Account REST reads and unsigned operations (cancel, leverage) |

## API Key

Create a key in the EVEDEX web app under **Settings → API → Create API Key**. It is sent as
the `X-API-Key` header for Exchange REST account calls. It cannot create action
signatures, and this client's private WebSocket implementation requires an owner JWT
session. Unsigned operations such as cancel and leverage changes are authorized by
the API key, so treat it as a sensitive credential.

```bash
# .env
EVEDEX_API_KEY="your_api_key"
```

```python
from typed_evedex import Evedex

async with Evedex.new() as client:
  positions = await client.exchange.positions.list()
  orders = await client.exchange.orders.opened()
```

## One-Click Trading: Delegate Key

Authorize a separate One-Click Trading wallet in the EVEDEX app and create an
exchange-scoped API key for the same account. Export only the authorized OCT key.
The expected identity is the `wallet` field of that API key's exchange account,
not the delegate address or a guessed smart-account address.

```python
import os
from typed_evedex import Evedex

delegate_key = os.environ['EVEDEX_DELEGATE_PRIVATE_KEY']
expected_exchange_wallet = os.environ['EVEDEX_OWNER_ADDRESS']
api_key = os.environ['EVEDEX_API_KEY']

async with Evedex.new(
  delegate_private_key=delegate_key,
  owner_address=expected_exchange_wallet,
  api_key=api_key,
) as client:
  orders = await client.exchange.orders.opened()
```

All three arguments must be explicit. This mode never reads an owner key from the
environment or signs in with the delegate. Entering the client validates API-key
identity and delegate registration; the first private REST call also validates
when using a client without a context manager. Failed validation closes an entered
client and prevents trading. The backend still enforces revocation on later trades.
Owner mode remains unchanged.

Trading signatures use the OCT key; REST authentication uses the API key.
Withdrawals (including sign-only and presigned sends), API-key management, account
creation and other nontrading writes fail locally. Private streams fail clearly:
a delegate/API-key pair supplies no owner JWT. REST fill history is available, but
this library does not claim exactly-once stream delivery across restarts. A reliable
consumer needs durable reconciliation and an acknowledgement boundary; do not use
in-memory deduplication as a substitute. No JWT or private stream is created implicitly. An application may explicitly supply
an ownerless `stream_session` for the same environment, provisioned and persisted
outside this client. It must share the HTTP pool and contain no owner signing key.
Delegate REST restrictions and withdrawal refusal remain enforced. Browser/session
storage and renewal lifecycles belong to the application, not this constructor.

The published crypto 1.1.6 and current browser use `uint32` leverage in order
EIP-712 structs. This client follows that schema, including the resulting change
to signatures for small leverages. Revocation: the owner smart account calls
`setDelegate(delegate, 0)`; deleting the API key cuts off that REST credential.

## Full Access: Wallet Private Key

Set the private key of the wallet that owns your EVEDEX account. `EVEDEX_ADDRESS` is
optional; when set, the client checks it matches the key. The key must be the account's
own externally owned address, not a smart-account wallet.

```bash
# .env
EVEDEX_PRIVATE_KEY="0x..."
EVEDEX_ADDRESS="0x..."  # optional
```

With a private key the client handles two signing layers for you:

1. **Session (Sign-In with Ethereum).** On the first private call it fetches a nonce,
   signs an EIP-4361 message and receives a short-lived JWT access token plus a refresh
   token. It refreshes the access token before it expires and signs in again if a refresh
   is refused. `client.auth.session.logout()` and `revoke()` end the session explicitly.
2. **EIP-712 action signatures.** Order placement and replacement, position close, TP/SL
   create/update and withdrawal carry a wallet signature in the request body. The client
   builds the typed data, adds the chain id and a fresh order id, and signs it. Cancels and
   leverage changes are not signed.

An owner JWT is a broad account session: it can authorize settings changes and
session/key management, not just reads. Trading-principal withdrawals still require
the separate EIP-712 withdrawal signature. Refresh exchanges the refresh token for a
new access/refresh pair without another owner signature; an inactive refresh token
requires a fresh sign-in. Lifetimes are server-controlled: inspect the issued expiry
rather than assuming a permanent session. See the [authorization documentation](https://docs.evedex.com/developers/developers/authorization).

If both variables are set, Exchange REST calls authenticate with the API key and the private
key still signs actions, opens the session for the Auth service, and opens private channels.

A wallet that has never used EVEDEX has no exchange account yet; private Exchange calls
then raise `AuthError` (`user_not_found_error`). Create it once:

```python
from typed_evedex import Evedex

async with Evedex.new() as client:
  user = await client.exchange.account.create()
  print(user.get('exchangeId'))
```

## Managing API Keys

With the private key you can manage API keys from code:

```python
from typed_evedex import Evedex

async with Evedex.new() as client:
  issued = await client.auth.api_keys.create('read-only bot', scopes=['exchange'])
  print(issued['apiKey'])  # shown only now and on regenerate
  keys = await client.auth.api_keys.list()
  await client.auth.api_keys.delete(issued['id'])
```

## Sign a Withdrawal Now, Send It Later

`client.exchange.transfers.withdraw(...)` signs and sends in one call. To keep a record of
the exact request before it leaves, sign it first, store it, then send it:

```python
from dataclasses import asdict
import json

from typed_evedex import Evedex, SignedWithdrawal

async with Evedex.new() as client:
  signed = client.exchange.transfers.sign_withdraw('0x...', amount='25')  # no network
  stored = json.dumps(asdict(signed))  # persist this

  restored = SignedWithdrawal(**json.loads(stored))
  transfer = await client.exchange.transfers.send_signed(restored)
  print(transfer['id'], transfer['status'])
```

`sign_withdraw` needs the wallet private key and makes no request; the amount is rounded
down to 8 places. `send_signed` sends `signed.body` unchanged and adds only the API key or
session token, so the stored object holds no credential.

The signed message covers only the recipient and the amount: it has no nonce and does not
expire. Sending the same `SignedWithdrawal` twice withdraws twice, and two withdrawals of
the same amount to the same recipient have the same `signature` and `digest`. The venue's
transfer `id` exists only once the withdrawal is accepted, so to find out whether a stored
withdrawal went through, list recent transfers (`client.exchange.transfers.list(...)`) and
match on amount and time. A `twofa` code is part of the signed body and goes stale, so send
such a withdrawal soon after signing it.

## Demo Environment

`Evedex.new(env='demo')` targets `evedex.io`, with its own accounts and the `EVEDEX_DEMO_`
prefix: `EVEDEX_DEMO_PRIVATE_KEY`, `EVEDEX_DEMO_API_KEY`, `EVEDEX_DEMO_ADDRESS`. Demo
instrument names carry a suffix (`BTCUSD:DEMO`). Explicit arguments override the
environment variables:

```python
from typed_evedex import Evedex

async with Evedex.new(env='demo', private_key='0x...') as client:
  status = await client.exchange.account.faucet.check()
```


### Externally provisioned stream sessions

`Evedex.new(..., stream_session=session)` can combine delegate REST trading with an
owner JWT for private streams. The session must use the same environment and have
`account=None`; it cannot fall back to owner signing. The client ties it to
`owner_address`: a private stream fails with `AuthError` if the session's login is
another wallet's, before any channel is subscribed. Ownerless sessions without
tokens fail with a login-required error when a private stream subscribes. The
session is used only for private streams: every REST call, including orders,
replaces, position close, leverage changes, TP/SL and cancels, goes out with the API
key alone, so an expired or revoked session never blocks trading. A subscribe refused
with token-expired code 109 refreshes and retries once. Other stream failures remain
visible; the consumer owns reconnection and fill-history reconciliation. Refreshing
tokens does not retroactively replace a token already sent to a subscription.
