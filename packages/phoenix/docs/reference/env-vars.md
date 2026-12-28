# Environment Variables

`Phoenix.new()` reads three variables:

| Variable | Value | Used for |
| - | - | - |
| `PHOENIX_PRIVATE_KEY` | A Solana keypair, 64 bytes in base58 | Signing transactions and logging in |
| `PHOENIX_AUTHORITY` | Address of the wallet that owns the account | Only when the key is not the wallet's own |
| `PHOENIX_RPC_URL` | URL of a Solana mainnet node | `client.transactions` and `client.contract.views` |

```bash
PHOENIX_PRIVATE_KEY="your_base58_keypair"
PHOENIX_RPC_URL="https://your-node.example"
```

- Passing `private_key` or `authority` leaves both of the first two unread: they are never mixed.
- `rpc_url` is separate: the variable is read whenever you do not pass it.
- `Phoenix.new(public=True)` reads none of them.
- Without `public=True`, and with neither a key nor an authority, `Phoenix.new()` raises `AuthError`.

See [Wallet & Node Setup](../authenticated-setup.md).
