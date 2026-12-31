# Wallet & Node Setup

Reading needs no credentials: `Phoenix.new(public=True)` gives market data, any trader's
account and the archive. Phoenix has no API keys. Trading takes a Solana wallet's key, and a
Solana node to send transactions through.

| Setting | Environment variable | What it is |
| - | - | - |
| `private_key` | `PHOENIX_PRIVATE_KEY` | A Solana keypair, 64 bytes in base58. It signs transactions and logs in |
| `authority` | `PHOENIX_AUTHORITY` | Address of the wallet that owns the Phoenix account. By default, the key's own |
| `rpc_url` | `PHOENIX_RPC_URL` | URL of a Solana mainnet node. There is no default |

```bash
# .env
PHOENIX_PRIVATE_KEY="your_base58_keypair"
PHOENIX_RPC_URL="https://your-node.example"
```

```python
from dotenv import load_dotenv
from typed_phoenix import Phoenix

load_dotenv()  # pip install python-dotenv

async with Phoenix.new() as client:
  print(client.credentials.authority)
```

If you pass `private_key` or `authority`, neither is read from the environment. With only an
`authority` the client can build instructions and read, but not sign.

## Get the Key in Base58

Wallet apps export the key in this form. A file made by `solana-keygen` holds a list of
numbers instead. Convert it:

```python
from pathlib import Path
from solders.keypair import Keypair

key = Keypair.from_json(Path('id.json').read_text())
private_key = str(key)  # the 64 bytes in base58: a secret
```

Use a wallet that holds only what you trade with. To keep the wallet's key out of your program,
[trade with a separate key](how-to/trade-with-a-separate-key.md). It cannot
withdraw, but turn off its swaps too, as shown there: with them it can take the collateral.

## Choose a Node

Any Solana mainnet node works. The public one, `https://api.mainnet-beta.solana.com`, limits its
rate, so use a hosted node or your own to trade. It must keep recent transaction history, which
`transactions.receipt` and `transactions.expired` read.

The URL often contains a key. The client leaves it out of its errors and of `httpx`'s logs.

## Fund the Wallet

The key that signs pays Solana's fees, in SOL. Opening an account and some instructions also
create on-chain accounts, which take a deposit in SOL. The collateral is USDC in the same wallet.
Next: [Open an Account](how-to/open-an-account.md).

## Logins

A few calls need a login: `exchange.price_history`, `notifications`,
`trader.build_collateral_swap`, `invite.activate` and `streams.notifications`. The client logs in
by itself the first time, by signing a message with the key, and again when the session expires.
From then on every call carries the login, which Phoenix gives a higher rate limit.
