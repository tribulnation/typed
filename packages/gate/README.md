<p align="center">
  <a href="https://tribulnation.com/typed/gate">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://tribulnation.com/media/lockups/gate-dark.svg">
      <source media="(prefers-color-scheme: light)" srcset="https://tribulnation.com/media/lockups/gate-light.svg">
      <img alt="Typed Gate" src="https://tribulnation.com/media/lockups/gate-light.svg" width="520">
    </picture>
  </a>
</p>

<p align="center">
  <em>A fully typed, validated async client for the Gate API.</em>
</p>

<p align="center">
  <a href="https://pypi.org/project/typed-gate/">
    <img src="https://img.shields.io/pypi/v/typed-gate.svg" alt="PyPI version">
  </a>
  <a href="https://pypi.org/project/typed-gate/">
    <img src="https://img.shields.io/pypi/pyversions/typed-gate.svg" alt="Python versions">
  </a>
  <a href="https://tribulnation.com/typed/gate">
    <img src="https://img.shields.io/badge/docs-live-black" alt="Docs">
  </a>
  <a href="https://github.com/tribulnation/typed/blob/main/packages/gate/LICENSE">
    <img src="https://img.shields.io/pypi/l/typed-gate.svg" alt="License">
  </a>
</p>

---

- **Documentation**: [https://tribulnation.com/typed/gate](https://tribulnation.com/typed/gate)
- **Source Code**: [https://github.com/tribulnation/typed/tree/main/packages/gate](https://github.com/tribulnation/typed/tree/main/packages/gate)

---

```python
import asyncio

from typed_gate import Gate


async def main():
  async with Gate.new(public=True) as client:
    [ticker] = await client.spot.tickers(currency_pair='BTC_USDT')
    print(ticker['last'], ticker['highest_bid'], ticker['lowest_ask'])


asyncio.run(main())
```

Public data needs no API key.

> **Beta: only public data has run against Gate.**
>
> - **Signed calls, orders and transfers have never run on a real or test account**, only against a simulated Gate server. The same goes for withdrawals and private streams. They follow Gate's documentation.
> - Public data ran on the live exchange, over HTTP and WebSocket, with [a few exceptions](https://tribulnation.com/typed/gate/reference/products-and-coverage#what-was-tested-live).
> - Gate's EU site offers [no perpetuals](https://tribulnation.com/typed/gate/reference/products-and-coverage#gates-eu-site).

## Why Typed Gate?

- **🎯 Precise Types**: Every parameter and answer is typed: `Decimal` prices and sizes, `datetime` timestamps, closed sets of values as `Literal`.
- **✅ Runtime Validation**: HTTP answers, order replies and stream messages are validated by default, not just typed on paper.
- **⚡ Async First**: Async HTTP and WebSocket, for both data and order entry, built for concurrent workflows.
- **📚 Full Surface**: Spot, futures, options, stocks, CFDs, CrossEx, unified account, wallet, earn, loans and trading bots, not just the popular methods: 522 over HTTP, plus 115 streams and order entry over WebSocket.

## Installation

```bash
pip install typed-gate
```

## Your Account

Set `GATE_API_KEY` and `GATE_API_SECRET` ([API Keys Setup](https://tribulnation.com/typed/gate/api-keys)):

```python
from typed_gate import Gate

async with Gate.new() as client:
  for account in await client.spot.accounts():
    print(account)
```

Add `testnet=True` for the testnet, which needs its own key.

## What Is Where

```
client
├── spot                    Spot and margin trading
├── futures                 Perpetual futures
├── delivery                Dated futures
├── options                 Options
├── alpha                   Tokens that are not listed on spot yet
├── tradfi
│   ├── stock               Stocks
│   ├── stock_options       Options on stocks
│   └── cfd                 Contracts for difference
├── crossex                 Trading on other exchanges through Gate
│   └── prediction          Prediction markets
├── account                 Account details, API key information and self-trade prevention
│   ├── unified             The unified account and its loans
│   └── sub_account         Sub-accounts and their API keys
├── wallet                  Balances, deposits, transfers and withdrawal history
│   └── withdrawal          Withdraw, or send to another Gate user
├── earn                    Staking, dual investment, fixed term and auto-invest
│   ├── uni                 Simple Earn: flexible lending
│   └── launch              LaunchPool, HODLer airdrops and CandyDrop
├── isolated_margin         Isolated margin accounts and loans
├── multi_collateral_loan   Loans with several collaterals
├── flash_swap              Conversions
├── otc                     Fiat and stablecoins
├── p2p                     Trades between users
├── bot                     Trading bots
├── rebate                  Referrals and commissions
├── welfare                 Tasks and rewards for new users
├── announcement            News
└── streams                 WebSocket channels
    ├── spot, futures, delivery, options, crossex, announcement
    ├── tradfi              stock and cfd
    └── account             unified
```

## How To

- [Fetch Market Data](https://tribulnation.com/typed/gate/how-to/fetch-market-data)
- [Fetch Account Data](https://tribulnation.com/typed/gate/how-to/fetch-account-data)
- [Place & Manage Orders](https://tribulnation.com/typed/gate/how-to/place-and-manage-orders)
- [Paginate Through Results](https://tribulnation.com/typed/gate/how-to/paginate-through-results)
- [Listen To Live Streams](https://tribulnation.com/typed/gate/how-to/listen-to-live-streams)
- [Manage Deposits & Withdrawals](https://tribulnation.com/typed/gate/how-to/manage-deposits-and-withdrawals)

## Reference

- [API Keys Setup](https://tribulnation.com/typed/gate/api-keys)
- [Products & Coverage](https://tribulnation.com/typed/gate/reference/products-and-coverage)
- [Numbers](https://tribulnation.com/typed/gate/reference/numbers)
- [Async Usage](https://tribulnation.com/typed/gate/reference/async-usage)
- [Error Handling](https://tribulnation.com/typed/gate/reference/error-handling)
- [Environment Variables](https://tribulnation.com/typed/gate/reference/env-vars)
- [Timestamps](https://tribulnation.com/typed/gate/reference/timestamps)

## Design Philosophy

Typed Gate follows the principles outlined in [this blog post](https://tribulnation.com/blog/clients).

*Details matter. Developer experience matters.*

## License

MIT — see [LICENSE](https://github.com/tribulnation/typed/blob/main/packages/gate/LICENSE).
