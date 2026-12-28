# Environment Variables

`GMX.new()` reads one optional variable:

| Variable | Value | Used for |
| - | - | - |
| `GMX_PRIVATE_KEY` | The wallet's private key, hex | Signing orders, subaccount approvals and transactions |

```bash
GMX_PRIVATE_KEY="0x..."
```

- It is needed unless you pass `private_key` or build with `public=True`. Otherwise `GMX.new()`
  raises `AuthError`.
- `private_key` replaces it, and takes an `eth_account` `LocalAccount` too.
- `public=True` does not read it, and raises `ValueError` together with `private_key`.

Every read works without it: see [Wallet Setup](../wallet-setup.md). The client reads the process
environment only; load a `.env` file yourself, for example with `python-dotenv`.

The node's URL does not come from the environment either: pass [`rpc_url`](chains.md#your-node).

## Service URLs

To use other hosts, such as a proxy or a test server, pass `urls`. Each key replaces one default of
the client's chain:

```python
from typed_gmx import GMX

async with GMX.new(public=True, urls={'api': 'https://arbitrum.gmxapi.ai'}) as client:
  tickers = await client.api.markets.tickers()
```

| Key | Replaces | On Arbitrum |
| - | - | - |
| `api` | The GMX API's host, without a version | `https://arbitrum.gmxapi.io` |
| `oracle` | The oracle API's host | `https://arbitrum-api.gmxinfra.io` |
| `indexer` | The indexer's GraphQL URL | One for the three mainnets |
| `stream` | The WebSocket | `wss://arbitrum.gmxapi.io/v1/stream` |

GMX runs the API on two hosts per mainnet, `gmxapi.io` and `gmxapi.ai`, that do **not** share their
order and withdrawal records. The client never switches by itself: prepare, submit, resend and
follow an order on the same one. Only `arbitrum.gmxapi.io` serves `api.markets.book`,
`api.markets.candles` and the stream.
