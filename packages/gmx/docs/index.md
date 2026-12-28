# Typed GMX

> A fully typed, validated async client for the GMX API.

```python
from typed_gmx import GMX

async with GMX.new(public=True) as client:
  [eth] = await client.api.markets.tickers(symbols=['ETH/USD [WETH-USDC]'])
  print(eth['markPrice'] / 10**30, eth['fundingRateLong'] / 10**30)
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
yours to check. See [Place Orders](how-to/place-orders.md).

`client.transactions` signs what `client.contracts` builds with the same wallet, sends it through your
node (`rpc_url`) and reads its receipt. It works while GMX's API or relayer is down: see
[Use the Contracts](how-to/use-the-contracts.md#when-gmxs-api-is-down).

The chains are Arbitrum (the default), Avalanche, MegaETH and Arbitrum Sepolia, the testnet. They do
not all have the same calls: see [Chains & Nodes](reference/chains.md).

Amounts and prices are integers, mostly with 30 decimals, and prices come in two formats. Read
[Numbers & Units](reference/numbers.md) before you compute with them.

## How To

- [Fetch Market Data](how-to/fetch-market-data.md)
- [Fetch Account Data](how-to/fetch-account-data.md)
- [Query History](how-to/query-history.md)
- [Place Orders](how-to/place-orders.md)
- [Edit & Cancel Orders](how-to/edit-and-cancel-orders.md)
- [Trade With a Subaccount](how-to/trade-with-a-subaccount.md)
- [Use the Contracts](how-to/use-the-contracts.md)
- [Provide Liquidity](how-to/provide-liquidity.md)
- [Deposit & Withdraw](how-to/deposit-and-withdraw.md)
- [Paginate Through Results](how-to/paginate-through-results.md)
- [Listen To Live Streams](how-to/listen-to-live-streams.md)

## Reference

- [Wallet Setup](wallet-setup.md)
- [Numbers & Units](reference/numbers.md)
- [Chains & Nodes](reference/chains.md)
- [Async Usage](reference/async-usage.md)
- [Error Handling](reference/error-handling.md)
- [Environment Variables](reference/env-vars.md)
- [Timestamps](reference/timestamps.md)

## Design Philosophy

Typed GMX follows the principles outlined in [this blog post](https://tribulnation.com/blog/clients).

*Details matter. Developer experience matters.*
