# Environment Variables

`OKX.new()` reads your API key from three variables. All of them are required, unless you pass `public=True`:

| Variable | Content |
|---|---|
| `OKX_API_KEY` | The API key |
| `OKX_API_SECRET` | The secret key |
| `OKX_PASSPHRASE` | The passphrase that you chose when you created the key |

```bash
OKX_API_KEY="your_api_key"
OKX_API_SECRET="your_secret_key"
OKX_PASSPHRASE="your_passphrase"
```

- The arguments `api_key`, `api_secret` and `passphrase` take precedence.
- The client does not read `.env` files. Load them first, for example with `python-dotenv`.
- The site and demo trading have no variables: pass `site=...` and `demo=True`. A demo key uses the same three variables.

See [API Keys Setup](../api-keys.md) to create a key.
