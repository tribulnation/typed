# Limits

What Ondo Perps itself limits, from its
[API guide](https://docs.ondoperps.xyz/api-reference/spot-api-guide#10-rate-limits) in December 2026.
Limits vary by account. The client does not slow down or retry for you: going over the rate limit of
requests raises `RateLimited`.

## Requests

| Request | Per second | Burst |
| --- | --- | --- |
| Placing, cancelling or amending one order | 30 | 60 |
| Placing a batch | 30 | 60 |
| Cancelling a batch | 10 | 20 |
| Cancelling every spot order | 2 | 5 |
| Listing orders | 10 | 60 |
| Listing fills | 30 | 15 |
| Most others | 10 | 60 |

These come from the spot guide. The
[public beta page](https://docs.ondoperps.xyz/public-beta) gives a lower default of 1 request per second
for the API, so check what your account gets.

Spot transfers are limited to 20 per hour. An account also has 30 orders and 30 cancels per second in
total, over perps and spot and all its API keys. Each order of a batch counts, and an amend counts as
an order.

## WebSocket

| Limit | Value |
| --- | --- |
| Messages sent per second | 25, with bursts of 50 |
| Size of a message sent | 32 KB |
| Connection without any message from you | closed after 180 seconds; the client's pings prevent it |

Going over the rate limit of messages closes the connection: every stream on it raises `NetworkError`. A
stream can cover many markets, which takes one message instead of one per market.

## Orders

- A batch holds up to 20 orders.
- `rejectAfter` is at most 30 seconds away.
- A `clientOrderId` has up to 64 letters, digits, `_` or `-`.

## Reads

- Order books have up to 100 levels per side.
- A page holds up to 1000 rows.

## Timeouts

These are the client's own: 5 seconds for each step of a REST request, such as connecting or waiting
for the reply, and 10 seconds for a WebSocket reply. After that it raises `NetworkError`.
