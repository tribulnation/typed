# Environment Variables

`EdgeX.new()` reads each credential but the wallet key from its variable when you do not pass
the argument.

| Variable | Argument | Needed for |
| --- | --- | --- |
| `EDGEX_ACCOUNT_ID` | `account_id` | every private call |
| `EDGEX_API_KEY` | `api_key` | every private call |
| `EDGEX_API_SECRET` | `api_secret` | every private call |
| `EDGEX_PASSPHRASE` | `passphrase` | every private call |
| `EDGEX_SIGNER_PRIVATE_KEY` | `signer_private_key` | placing, amending and chasing orders, switching margin mode |
| `EDGEX_WALLET_PRIVATE_KEY` | `wallet_private_key` | transfers and withdrawals |

The first four are required unless you pass `public=True`, which reads no variable. The two
private keys are optional, in hex.

- `EDGEX_SIGNER_PRIVATE_KEY` is read only when the API key comes from the environment too. If
  you pass `api_key`, pass `signer_private_key` as well to sign orders.
- `EDGEX_WALLET_PRIVATE_KEY` is never read by `EdgeX.new()`. Each transfer or withdrawal reads
  it, unless you passed `wallet_private_key`, and the client does not keep it.

```bash
# .env
EDGEX_ACCOUNT_ID="your_account_id"
EDGEX_API_KEY="your_api_key"
EDGEX_API_SECRET="your_api_secret"
EDGEX_PASSPHRASE="your_passphrase"
EDGEX_SIGNER_PRIVATE_KEY="0x..."
```

The client does not load `.env` files itself: use `python-dotenv` or your shell. See
[Authenticated Setup](../authenticated-setup.md) for where to find each value.
