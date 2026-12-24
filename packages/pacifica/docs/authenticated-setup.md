# Authenticated Setup

Pacifica has no API secrets. An account is a wallet address, and requests that change
something are signed with a private key. Anyone can read an account by its address.

| Client | Needs | Can do |
| --- | --- | --- |
| `Pacifica.new(public=True)` | nothing | market data, and any account when you pass `account` to the call |
| `Pacifica.new(account=...)` | address | the same, with that account as the default |
| `Pacifica.new(account=..., private_key=...)` | address and key | everything the key is allowed to sign |

## Environment Variables

```bash
# .env
PACIFICA_ACCOUNT="your_account_address"
PACIFICA_PRIVATE_KEY="your_private_key"
```

```python
from dotenv import load_dotenv
from typed_pacifica import Pacifica

load_dotenv()

async with Pacifica.new() as client:
  info = await client.account.info()
  print(info['account_equity'], info['fee_level'])
```

## Solana And EVM Accounts

The key's format decides how requests are signed:

| Account | Address | Private key |
| --- | --- | --- |
| Solana | base58 | base58, the 64-byte key a Solana wallet exports |
| EVM | `0x...` | `0x...` hex |

A Solana address and an EVM address are two separate Pacifica accounts, even if one person
owns both. A new account cannot trade until its first deposit.

## Agent Keys

An agent key signs for your account, so your wallet's own key can stay out of your program.
Create one on Pacifica's [API key page](https://app.pacifica.fi/apikey), then pass it with your
account's address:

```python
from typed_pacifica import Pacifica

client = Pacifica.new(
  account='YOUR_ACCOUNT_ADDRESS',
  private_key='YOUR_AGENT_PRIVATE_KEY',
)
```

Always give both. With only `private_key`, the client acts for the key's own address, and does
not read `PACIFICA_ACCOUNT`.

Keep an agent key as safe as your wallet's key: it can trade, and Pacifica also accepts
withdrawals signed by one, though only to the account's own address. Managing agent keys, builder
codes and two-factor authentication needs the account's own key. With it, you can also bind and
revoke agent keys from code:

```python
from typed_pacifica import Pacifica

async with Pacifica.new() as client:
  await client.agent_keys.bind('AGENT_ADDRESS')
  await client.agent_keys.revoke('AGENT_ADDRESS')
```

## API Key

A Pacifica API key only raises your [rate limits](reference/limits.md). It gives no access by
itself, except that the `account_liquidations` stream needs one that belongs to the account.
Create it once and store it as `PACIFICA_API_KEY`, or pass it as `api_key`:

```python
from typed_pacifica import Pacifica

async with Pacifica.new() as client:
  created = await client.api_config_keys.create()
  api_key = created['api_key']
```

## Testnet

Testnet has its own accounts, balances and keys, and reads `PACIFICA_TESTNET_*` variables:

```python
from typed_pacifica import Pacifica

async with Pacifica.new(network='testnet') as client:
  info = await client.account.info()
```

Try signed calls there first. This client's signed calls have been run on testnet. On mainnet, one
small BTC cycle has been run with an agent key: rest and cancel an order, buy, and close reduce-only.
Both used EVM accounts. No order has been placed with a Solana account yet.
