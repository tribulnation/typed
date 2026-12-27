# Products & Coverage

The client has every call and channel of [Gate's API v4](https://www.gate.com/docs/developers/apiv4/en/), except the few that its documentation marks as replaced. `client.earn.launch` and `client.welfare` are only documented by [Gate's own SDK](https://github.com/gate/gateapi-python).

| Section | Product |
|---|---|
| `client.spot` | Spot and margin trading |
| `client.futures` | Perpetual futures |
| `client.delivery` | Dated futures |
| `client.options` | Options |
| `client.alpha` | Tokens that are not listed on spot yet |
| `client.tradfi.stock`, `client.tradfi.stock_options` | Stocks and their options |
| `client.tradfi.cfd` | Contracts for difference |
| `client.crossex`, `client.crossex.prediction` | Trading on other exchanges through Gate, and prediction markets |
| `client.account`, `client.account.sub_account`, `client.rebate` | Your account, sub-accounts and referrals |
| `client.account.unified` | The unified account, and its loans |
| `client.wallet`, `client.wallet.withdrawal` | Balances, deposits, transfers and withdrawals |
| `client.earn`, `client.earn.uni` | Staking, savings and structured products |
| `client.earn.launch` | LaunchPool staking, HODLer airdrops and CandyDrop events |
| `client.isolated_margin`, `client.multi_collateral_loan` | Margin accounts and loans |
| `client.flash_swap`, `client.otc`, `client.p2p` | Conversions, fiat and trades between users |
| `client.bot` | Trading bots |
| `client.welfare` | Tasks and rewards for new users |
| `client.announcement` | News |
| `client.streams` | WebSocket channels of spot, futures, options, stocks, CFDs, CrossEx, the unified account and announcements |

## Testnet

`Gate.new(testnet=True)` uses Gate's testnet. Its WebSockets only have spot, options, and perpetual and dated futures settled in USDT or BTC. Asking for another one raises `LogicError`.

The testnet has fewer markets than the live exchange. On 2026-12-27, its perpetuals settled in BTC and its dated futures did not answer.

## Gate's EU Site

Gate's EU site (gate.com/en-eu) offers no perpetuals. On 2026-12-27 it had spot trading and conversions, and no futures. Its form for API keys had no permission for futures, options or the unified account, and showed no testnet keys.

## Not Included

The binary (SBE) version of some channels. The same data is in the normal channels.

## What Was Tested Live

Public data ran on the live exchange, over HTTP and WebSocket. The exceptions are:

- `client.earn.dual_stock_project_recommend`, which did not answer
- dated futures settled in BTC, of which Gate listed none
- [channels that sent nothing](../how-to/listen-to-live-streams.md#not-tested-live) while they were tested

**Signed calls, orders and transfers have never run on a real or test account**, and neither have withdrawals or private channels. They follow Gate's documentation, and only ran against a simulated Gate server.
