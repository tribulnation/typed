# Environment Variables

| Variable | Read when | Holds |
| --- | --- | --- |
| `VARIATIONAL_PRIVATE_KEY` | `environment='mainnet'`, the default | the private half of a mainnet API key |
| `VARIATIONAL_TESTNET_PRIVATE_KEY` | `environment='testnet'` | the private half of a testnet API key |

`Variational.new(private_key=...)` takes precedence over both, and `Variational.new(public=True)` reads neither. See [API Keys Setup](../api-keys.md).
