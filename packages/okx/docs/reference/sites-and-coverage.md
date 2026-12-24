# Sites & Coverage

## Sites

OKX runs four separate sites. Accounts and API keys belong to one of them.

| `site` | Registered on | HTTP host | WebSocket host | WebSocket host, demo |
|---|---|---|---|---|
| `'global'` (default) | `www.okx.com` | `openapi.okx.com` | `ws.okx.com` | `wspap.okx.com` |
| `'eea'` | `my.okx.com` | `eea.okx.com` | `wseea.okx.com` | `wseeapap.okx.com` |
| `'us'` (US and Australia) | `app.okx.com` | `us.okx.com` | `wsus.okx.com` | `wsuspap.okx.com` |
| `'tr'` (Türkiye) | `tr.okx.com` | `tr.okx.com` | `ws.okx.com` | `wspap.okx.com` |

```python
from typed_okx import OKX

async with OKX.new(site='us', public=True) as client:
  print(await client.public.time())
```

With `demo=True` the client uses demo trading on the same site. It needs a demo key, except for public data. OKX's documentation for Türkiye does not cover demo trading.

## Not Every Site Has Everything

The client has the same methods for every site, but OKX offers less on the regional ones. According to its documentation:

| Methods | Sites |
|---|---|
| Spot trading, funding, most sub-account methods, basic market data | All |
| Positions, funding rate history, mark and index prices, open interest | All but Türkiye |
| Options data, greeks, market maker protection, `mass_cancel` | Global, US |
| `trade.easy_convert` | Global, US, Türkiye |
| `account.set_leverage`, `trade.close_position`, manual borrowing, fiat trades | Global, EEA |
| `client.statistics`, event contracts, account mode changes, position builder | Global |
| `client.spread`, `client.block`, `client.trading_bot`, `client.copy_trading`, `client.glp`, and their streams | Global |
| `client.sbe`, `client.streams.sbe` | Global, Türkiye |
| `finance.on_chain_earn`, and `balance`, `purchase_redeem` and `lending_history` of `finance.simple_earn` | Global, EEA |
| The rest of `client.finance`, except the next row | Global |
| `finance.simple_earn.private_lending_rate_summary` and `private_lending_rate_history`, `account.interest_rate_loan_quota` | EEA |
| `affiliate.invitee_detail` | All |
| `affiliate`: `performance_summary`, `invitee_list`, `invitee_relation`, `link_list` | Global, EEA |
| `affiliate`: `co_inviter_list`, `sub_affiliate_list` | Global |
| `affiliate.tvb` | EEA |

Some regional sites also answer methods that they do not document. If a site does not have a method, the call raises an `ApiError`, usually without a `code` and with HTTP status 404 or 302 in its message.

## Partner Programs

These only work if your account is in the program:

| Section | Program |
|---|---|
| `client.affiliate` | Affiliates: performance, invitees and links. `affiliate.tvb` is for the Trading Volume Bonus, an incentive model of the EEA site |
| `client.broker` | Brokers: `broker.dma` for DMA brokers, and `broker.fd` for fully disclosed ones. OKX does not say on which sites |
| `client.glp` | Global Liquidity Program for market makers: `glp` for GLP-A and GLP-B, and `glp.c` for GLP-C, which OKX says may still change. `glp.instrument_types` is public |

```python
from typed_okx import OKX

async with OKX.new() as client:
  print(await client.affiliate.performance_summary(period_type='last_30d'))
  for invitee in await client.affiliate.invitee_list(limit=100):
    print(invitee['totalVol'], invitee['totalCommission'])
```

## Not Included

Methods return only the `data` of OKX's answer, which leaves out `totalPage` of the affiliate lists, and `inTime` and `outTime` when you place, amend or cancel orders. `client.sbe.trade` does return these two.

## What Was Tested Live

Public data was tested on the live exchange, `sbe.books` included. Private methods were tested on the EEA site with spot trading and one X-Perp contract; on the other sites, and in demo trading, they follow OKX's documentation.

These were **not tested live** on any site, or need something special from your account:

| Area | Methods |
|---|---|
| Moving funds | `funding`: `transfer`, `transfer_state`, `withdraw`, `cancel_withdrawal`, `unlock_deposit` |
| Conversions | `funding.convert`: `estimate_quote`, `trade`. `trade`: `easy_convert` |
| Fiat | `funding.fiat`: `trade_quote`, `trade`, `create_withdrawal`, `cancel_withdrawal`, `deposit`, `withdrawal` |
| Statement files | `account`: `request_bills_history`, `bills_history`. `funding`: `request_monthly_statement`, `monthly_statement` |
| Account settings | `account`: every `set_...` method, `activate_feature`, `activate_option`, `account_level_switch_preset`, `demo_adjust_balance` |
| Margin and borrowing | `account`: `adjust_margin`, `max_loan`, `spot_manual_borrow_repay`, `greeks`, `liquidity_booster_budget`. `trade`: `one_click_repay`, `one_click_repay_v2`, `one_click_repay_currencies`, `one_click_repay_history` |
| Position tools | `account`: `position_builder`, `position_builder_graph`. `trade`: `close_position`, `order_precheck` |
| Market maker protection | `account`: `mmp_config`, `set_mmp_config`, `mmp_reset`. `trade`: `mass_cancel` |
| VIP6 accounts | `account`: `move_positions`, `move_positions_history` |
| Sub-accounts | `subaccount`: all but `list`, `custody_list` and `transfer_history` |
| Earn | `finance`: everything in `stable_rewards`, `okusd` and `dual_investment`. `simple_earn`: `purchase_redeem`. `on_chain_earn`: `purchase`, `redeem`, `cancel`. `eth_staking`: `purchase`, `redeem`, `cancel_redeem`. `sol_staking`: `purchase`, `redeem` |
| Loans | `finance.flexible_loan`: `borrow`, `repay`, `adjust_collateral`, `max_loan` |
| Spread trading | `spread`: your orders and trades |
| Block trading | `block`: creating, canceling and executing RFQs and quotes, and the maker settings and protection |
| Bots | `trading_bot`: all but `orders_pending`, `orders_history` and the public methods of `grid` |
| Copy trading | `copy_trading`: all but the `public_...` methods |
| Partner programs | `affiliate`: all but `invitee_relation`, `co_inviter_list`, `sub_affiliate_list` and `tvb.invitee_relation`. `broker`: all. `glp`: all but `instrument_types` |
| Binary interface | `sbe.trade`: all. `streams.sbe`: all. It needs a Global or Türkiye account |
| Streams for a fee tier | `streams.market.books_tbt` and `streams.trade.fills` (VIP4), `streams.public.economic_calendar` (VIP1) |
| Streams of rare events | `streams.account.liquidation_warning`, `streams.public.adl_warning`, `streams.market.call_auction_details`, `streams.funding.deposits`, `streams.funding.withdrawals` |
| Streams of the products above | `streams.block`: `rfqs`, `quotes`, `trades`. `streams.spread`: `orders`, `trades`. `streams.copy_trading.lead_notification`. `streams.trading_bot.grid`: `positions`, `sub_orders` |

These work, but the fields of their rows follow OKX's documentation and were not confirmed with real data:

- `account`: `positions` (except of X-Perps), `positions_history`, `interest_accrued`, `spot_borrow_repay_history`, `auto_earn_info`
- `funding`: `bills`, `withdrawal_history`, `locked_deposits`, `non_tradable_assets`, `convert.history`, `fiat.deposit_history`, `fiat.withdrawal_history`, `fiat.withdrawal_payment_methods`, `fiat.trade_history`
- `subaccount`: `list`, `custody_list`, `transfer_history`
- `streams.account`: `positions`, `greeks`
- `trade`: `easy_convert_history`, `one_click_repay_history_v2`

- `finance`: `simple_earn.balance`, `simple_earn.lending_history`, `on_chain_earn.orders_active`, `on_chain_earn.orders_history`, `purchase_redeem_history` of ETH and SOL staking. `flexible_loan`: `loan_info`, `loan_history`, `interest_accrued`, `collateral_assets`
- `block`: `rfqs`, `quotes`, `trades`
- `trading_bot`: `orders_pending`, `orders_history`. `streams.trading_bot`: `grid.spot_orders`, `grid.contract_orders`, `recurring.orders`
- `affiliate`: `co_inviter_list`, `sub_affiliate_list`

When tested, `broker.dma.trades` answered `404` on every site, although OKX documents it, and `trading_bot.signal.signals` an empty response on the EEA site.

If a response does not match its type, the call raises `ValidationError`. Pass `validate=False` to that call to get the response as OKX sent it.
