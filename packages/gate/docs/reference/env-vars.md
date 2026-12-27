# Environment Variables

`Gate.new()` reads your API key from two variables. Both are required, unless you pass `public=True`:

| Variable | Content |
|---|---|
| `GATE_API_KEY` | The API key |
| `GATE_API_SECRET` | The secret |

- The arguments `api_key` and `api_secret` take precedence.
- The client does not read `.env` files. Load them first, for example with `python-dotenv`.
- The testnet has no variable: pass `testnet=True`. A testnet key uses the same two variables.

See [API Keys Setup](../api-keys.md) to create a key.
