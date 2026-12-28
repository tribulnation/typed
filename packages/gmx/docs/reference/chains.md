# Chains & Nodes

A client is bound to one chain when it is built. For two chains, build two clients.

```python
from typed_gmx import GMX

async with GMX.new(chain='avalanche', public=True) as client:
  print(client.chain, client.deployment.chain_id)
```

| `chain` | Chain id | |
| - | - | - |
| `'arbitrum'` | 42161 | The default |
| `'avalanche'` | 43114 | |
| `'megaeth'` | 4326 | |
| `'arbitrum-sepolia'` | 421614 | GMX's testnet |

## What Each Chain Lacks

| | Arbitrum | Avalanche | MegaETH | Testnet |
| - | - | - | - | - |
| `streams` | Yes | No | No | Only `prices` and `candles` |
| `api.markets.book`, `api.markets.candles` | Yes | No | No | No |
| `api.notifications`, `api.paxos_transit`, `api.pairs.solana` | Yes | No | No | No |
| `api.risk_oracle_markets` | Yes | Yes | No | No |
| `api.stats` | Yes | Yes | Yes | No |
| `indexer.position_fees_entity` | Yes | Yes | Yes | No |
| Edits and cancels of limit, stop, take-profit and TWAP orders | Delayed | Delayed | At once | Delayed |
| `contracts.order_change_router`, `sign(delayed=True)` | Yes | Yes | No | Yes |

A stream on a chain without one, or a contract that a chain does not have, raises `LogicError`
without a request. The other calls reach GMX, which answers with an error: `ApiError` or `BadRequest`.

On MegaETH, GMX has answered with an error to every quote of an `express` edit or cancel, while the
`classic` ones work: use [your own transaction](../how-to/use-the-contracts.md#edit-or-cancel) there.

`api.stats` covers every mainnet from any mainnet client: choose with `networks`. `api.pairs.solana`
is GMX on Solana, a separate protocol.

## The Testnet

`arbitrum-sepolia` runs the same API with its own contracts, markets and tokens, such as `USDC.SG`.
GMX does not document its hosts, so they can change without notice.

## Your Node

Contract reads (`contracts.reader`, `contracts.glv_reader` and the simulations) and
`client.transactions` go through a JSON-RPC node of the client's chain. There is no default: without
`rpc_url` they raise `LogicError`.

```python
from typed_gmx import GMX

async with GMX.new(public=True, rpc_url='https://arb1.arbitrum.io/rpc') as client:
  markets = await client.contracts.reader.get_markets(start=0, end=10)
```

Nothing else needs it: not `api`, `oracle`, `indexer` or `streams`, nor `client.sign`, nor building a
transaction. Public nodes limit their rate: prefer your own or a hosted one.

A node's URL often carries a key. The client leaves it out of its errors, but `httpx` logs every
URL at `INFO`: silence it with `logging.getLogger('httpx').setLevel('WARNING')`.

## Gas

A transaction is paid in the chain's native token: AVAX on Avalanche, ETH on the others.
`transactions.sign` accepts up to twice the latest block's gas price, plus a tip of 150 wei on
Avalanche, whose nodes refuse a transaction without one. The wallet must hold enough for that, but
pays the block's own price. `max_fee_per_gas` sets another limit.

## Execution Fee

The `executionFee` of a request pays the keeper that executes it, in the native token's wei. What is
left over is refunded. GMX sets a minimum, in gas units times the gas price. Under it the transaction
would revert, and `transactions.sign` raises `ApiError` with the code `InsufficientExecutionFee`; its
message gives the minimum, then your fee. MegaETH's public node does not say so: the code is then `3`.

For orders:

| Millions of gas units | Arbitrum | Avalanche | MegaETH | Testnet |
| - | - | - | - | - |
| Minimum of an increase, or of a decrease without a swap | 4.1 | 5.3 | 7.4 | 22.2 |
| Minimum of a decrease with `decreasePositionSwapType` 1 or 2 | 5.1 | 6.3 | 9.0 | 26.6 |
| More for each market in an order's `swapPath` | 1.3 | 1.3 | 1.8 | 5.9 |
| With a margin, without a `swapPath` | 15 | 15 | 20 | 40 |

These are GMX's settings in December 2026. It can change them, and the gas price moves: leave a margin.
Your node gives the gas price (`eth_gasPrice`), and so do block explorers: at 0.02 gwei, 15 million units
are `15 * 10**6 * 2 * 10**7` wei. Deposits, withdrawals and swap orders have other minimums. With GMX's
API you can instead take the fee of a quote: `api.orders.txns.prepare` with `'mode': 'classic'`.

## Contract Addresses

`client.deployment.contracts` has the addresses by the names that GMX gives its contracts: `Router` is
what tokens are approved to, and `OrderVault`, `DepositVault`, `WithdrawalVault`, `ShiftVault` and
`GlvVault` are where a transaction pays.

```python
from typed_gmx import GMX

client = GMX.new(public=True)
print(client.deployment.contracts['OrderVault'])
```

GMX sometimes replaces a contract. The addresses come with the package, so keep it up to date, and
compare them with [GMX's list](https://docs.gmx.io/docs/api/contracts/addresses/).
