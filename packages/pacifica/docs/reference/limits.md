# Limits

What Pacifica itself limits, from its
[rate limit docs](https://docs.pacifica.fi/api-documentation/api/rate-limits) in December 2026. The
client does not slow down or retry for you: going over a rate limit raises `RateLimited`.

## Requests

Each request costs credits, counted over the last 60 seconds. An account and its subaccounts share
one quota.

| Caller | Credits per 60 seconds |
| --- | --- |
| No API key, per IP address | 100 |
| API key, fee tier 1 | 300 |
| API key, fee tiers 2 to 5 | 600, 1200, 2400, 6000 |
| API key, VIP 1 to 3 | 12000, 24000, 30000 |

| Request | No API key | API key |
| --- | --- | --- |
| Most requests | 1 | 1 |
| Cancelling an order | 0.5 | 0.5 |
| Heavy reads | 3 to 12 | 1 to 4 |

Pacifica's docs number fee tiers from 1, while `client.markets.fee_levels()` numbers them from 0: tier 1
is level 0. To use an [API key](../authenticated-setup.md#api-key), set `PACIFICA_API_KEY`.

## WebSocket

| Limit | Value |
| --- | --- |
| Open connections per IP address | 255 |
| New connections per IP address per minute | 255 |
| Subscriptions per connection | 500 |
| Accounts followed per connection | 500 |
| Subscribe and unsubscribe messages per minute | 200 |
| Life of a connection | 24 hours |

## Orders

- An account can have 300 open orders per market at fee tier 1, and 1000 from tier 2. One more is
  refused with code `10`.
- Pacifica delays market orders and `GTC` and `IOC` limit orders by about 200 ms. `ALO` and `TOB`
  orders, edits and cancels are not delayed. One delayed order in a batch delays the whole batch.
- A batch holds 1 to 10 actions.
- An order's expiry is 5 minutes to 30 days away.

## Reads

- Order books have 10 levels per side.
- `candles` covers at most 4000 candles per call.
- `orders.history` returns at most 100 orders per page. Trades, funding payments and balance changes
  return at most 4000.
- `trade_history` covers at most 30 days when you set both `start_time` and `end_time`.

## Timeouts

These are the client's own: 5 seconds for each step of a REST request, such as connecting or waiting
for the reply, and 10 seconds for a WebSocket reply. After that it raises `NetworkError`.
