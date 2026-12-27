# Typed Gate

> A fully typed, validated async client for the Gate API.

```python
from typed_gate import Gate

async with Gate.new(public=True) as client:
  [ticker] = await client.spot.tickers(currency_pair='BTC_USDT')
  print(ticker['last'], ticker['highest_bid'], ticker['lowest_ask'])
```

Public data needs no API key.

> **Beta: only public data has run against Gate.**
>
> - **Signed calls, orders and transfers have never run on a real or test account**, only against a simulated Gate server. The same goes for withdrawals and private streams. They follow Gate's documentation.
> - Public data ran on the live exchange, over HTTP and WebSocket, with [a few exceptions](reference/products-and-coverage.md#what-was-tested-live).
> - Gate's EU site offers [no perpetuals](reference/products-and-coverage.md#gates-eu-site).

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

Set `GATE_API_KEY` and `GATE_API_SECRET` ([API Keys Setup](api-keys.md)):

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

- [Fetch Market Data](how-to/fetch-market-data.md)
- [Fetch Account Data](how-to/fetch-account-data.md)
- [Place & Manage Orders](how-to/place-and-manage-orders.md)
- [Paginate Through Results](how-to/paginate-through-results.md)
- [Listen To Live Streams](how-to/listen-to-live-streams.md)
- [Manage Deposits & Withdrawals](how-to/manage-deposits-and-withdrawals.md)

## Reference

- [API Keys Setup](api-keys.md)
- [Products & Coverage](reference/products-and-coverage.md)
- [Numbers](reference/numbers.md)
- [Async Usage](reference/async-usage.md)
- [Error Handling](reference/error-handling.md)
- [Environment Variables](reference/env-vars.md)
- [Timestamps](reference/timestamps.md)

## Design Philosophy

Typed Gate follows the principles outlined in [this blog post](https://tribulnation.com/blog/clients).

*Details matter. Developer experience matters.*
