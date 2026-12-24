# Environment Variables

`Pacifica.new()` reads these variables when the matching argument is not passed. Mainnet uses the
`PACIFICA_` prefix, and `network='testnet'` the `PACIFICA_TESTNET_` prefix.

| Mainnet | Testnet | Argument | Needed for |
| --- | --- | --- | --- |
| `PACIFICA_ACCOUNT` | `PACIFICA_TESTNET_ACCOUNT` | `account` | reading your account by default; required with an agent key |
| `PACIFICA_PRIVATE_KEY` | `PACIFICA_TESTNET_PRIVATE_KEY` | `private_key` | orders and every other signed call |
| `PACIFICA_API_KEY` | `PACIFICA_TESTNET_API_KEY` | `api_key` | optional; higher rate limits |

```bash
# .env
PACIFICA_ACCOUNT="your_account_address"
PACIFICA_PRIVATE_KEY="your_private_key"
PACIFICA_API_KEY="your_api_key"
```

How they combine:

- Without an account, the client uses the private key's own address.
- A `private_key` argument is never paired with the account in the environment. Pass `account` too
  if it is an agent key.
- An `account` argument is paired with the private key in the environment. For a client that can
  only read, leave `PACIFICA_PRIVATE_KEY` unset.
- With `public=True`, only the API key is read.

See [Authenticated Setup](../authenticated-setup.md) for where each value comes from.
