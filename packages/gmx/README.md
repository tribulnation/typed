<p align="center">
  <a href="https://tribulnation.com/typed/gmx">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://tribulnation.com/media/lockups/gmx-dark.svg">
      <source media="(prefers-color-scheme: light)" srcset="https://tribulnation.com/media/lockups/gmx-light.svg">
      <img alt="Typed GMX" src="https://tribulnation.com/media/lockups/gmx-light.svg" width="520">
    </picture>
  </a>
</p>

<p align="center">
  <em>A fully typed, validated async client for the GMX API.</em>
</p>

<p align="center">
  <a href="https://pypi.org/project/typed-gmx/">
    <img src="https://img.shields.io/pypi/v/typed-gmx.svg" alt="PyPI version">
  </a>
  <a href="https://pypi.org/project/typed-gmx/">
    <img src="https://img.shields.io/pypi/pyversions/typed-gmx.svg" alt="Python versions">
  </a>
  <a href="https://tribulnation.com/typed/gmx">
    <img src="https://img.shields.io/badge/docs-live-black" alt="Docs">
  </a>
  <a href="https://github.com/tribulnation/typed/blob/main/packages/gmx/LICENSE">
    <img src="https://img.shields.io/pypi/l/typed-gmx.svg" alt="License">
  </a>
</p>

---

- **Documentation**: [https://tribulnation.com/typed/gmx](https://tribulnation.com/typed/gmx)
- **Source Code**: [https://github.com/tribulnation/typed/tree/main/packages/gmx](https://github.com/tribulnation/typed/tree/main/packages/gmx)

---

```python
import asyncio

from typed_gmx import GMX

async def main():
  async with GMX.new(public=True) as client:
    [eth] = await client.api.markets.tickers(symbols=['ETH/USD [WETH-USDC]'])
    print(eth['markPrice'] / 10**30, eth['fundingRateLong'] / 10**30)

asyncio.run(main())
```

## Why Typed GMX?

- **🎯 Precise Types**: Typed inputs and responses for the GMX API, the oracle, the history indexer and the contracts, not `dict`/`Any`.
- **✅ Runtime Validation**: Responses and stream frames validated by default, not just typed on paper.
- **⚡ Async First**: Async HTTP, contract reads and WebSocket streams, built for concurrent workflows.
- **📚 Full Surface**: Markets, orders, subaccounts, GMX Accounts, liquidity and history, down to the contract calls, on four chains.

## Installation

```bash
pip install typed-gmx
```

## Surfaces

`GMX.new(chain=...)` binds one chain and composes five surfaces:

| Attribute | Serves | Needs |
| - | - | - |
| `client.api` | The GMX API: markets, prices, positions, orders, trades, subaccounts, GMX Accounts and statistics. `client.api.orders.txns` quotes, submits and follows orders | Nothing; a signed message to submit an order or a withdrawal |
| `client.oracle` | The oracle prices that orders execute at, signed prices, and candles | Nothing |
| `client.indexer` | History: tables of on-chain events, calculated queries, and raw GraphQL | Nothing |
| `client.contracts` | GMX's contracts: reads, and unsigned transactions for `client.transactions` | Your node (`rpc_url`) for reads |
| `client.streams` | Live prices, books, fills and candles | Nothing; Arbitrum, and in part its testnet |

`client.sign` signs an order, an edit or a cancel for GMX to relay, with the wallet in
`GMX_PRIVATE_KEY`. **It signs exactly what it is given**: a quote's price, fees and minimum output are
yours to check. See [Place Orders](https://tribulnation.com/typed/gmx/how-to/place-orders).

`client.transactions` signs what `client.contracts` builds with the same wallet, sends it through your
node (`rpc_url`) and reads its receipt. It works while GMX's API or relayer is down: see
[Use the Contracts](https://tribulnation.com/typed/gmx/how-to/use-the-contracts#when-gmxs-api-is-down).

The chains are Arbitrum (the default), Avalanche, MegaETH and Arbitrum Sepolia, the testnet. They do
not all have the same calls: see [Chains & Nodes](https://tribulnation.com/typed/gmx/reference/chains).

Amounts and prices are integers, mostly with 30 decimals, and prices come in two formats. Read
[Numbers & Units](https://tribulnation.com/typed/gmx/reference/numbers) before you compute with them.

## How To

- [Fetch Market Data](https://tribulnation.com/typed/gmx/how-to/fetch-market-data)
- [Fetch Account Data](https://tribulnation.com/typed/gmx/how-to/fetch-account-data)
- [Query History](https://tribulnation.com/typed/gmx/how-to/query-history)
- [Place Orders](https://tribulnation.com/typed/gmx/how-to/place-orders)
- [Edit & Cancel Orders](https://tribulnation.com/typed/gmx/how-to/edit-and-cancel-orders)
- [Trade With a Subaccount](https://tribulnation.com/typed/gmx/how-to/trade-with-a-subaccount)
- [Use the Contracts](https://tribulnation.com/typed/gmx/how-to/use-the-contracts)
- [Provide Liquidity](https://tribulnation.com/typed/gmx/how-to/provide-liquidity)
- [Deposit & Withdraw](https://tribulnation.com/typed/gmx/how-to/deposit-and-withdraw)
- [Paginate Through Results](https://tribulnation.com/typed/gmx/how-to/paginate-through-results)
- [Listen To Live Streams](https://tribulnation.com/typed/gmx/how-to/listen-to-live-streams)

## Reference

- [Wallet Setup](https://tribulnation.com/typed/gmx/wallet-setup)
- [Numbers & Units](https://tribulnation.com/typed/gmx/reference/numbers)
- [Chains & Nodes](https://tribulnation.com/typed/gmx/reference/chains)
- [Async Usage](https://tribulnation.com/typed/gmx/reference/async-usage)
- [Error Handling](https://tribulnation.com/typed/gmx/reference/error-handling)
- [Environment Variables](https://tribulnation.com/typed/gmx/reference/env-vars)
- [Timestamps](https://tribulnation.com/typed/gmx/reference/timestamps)

## Design Philosophy

Typed GMX follows the principles outlined in [this blog post](https://tribulnation.com/blog/clients).

*Details matter. Developer experience matters.*

## License

MIT — see [LICENSE](https://github.com/tribulnation/typed/blob/main/packages/gmx/LICENSE).
