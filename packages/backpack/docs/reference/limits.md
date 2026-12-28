# Limits

Backpack counts requests per minute, and answers with an error that raises `RateLimited` above the
limit. The client does not wait or retry for you.

| Limit | Per |
| --- | --- |
| 1000 per minute | account |
| 2000 per minute | IP address |
| 60 every 2 minutes, for order, fill and trade history together | IP address |

See [Backpack's documentation](https://docs.backpack.exchange/) for how much each call counts.

## Page Sizes

History calls return 100 rows by default and at most 1000, or 10000 for
`futures.funding_interval_rates`. See
[Paginate Through Results](../how-to/paginate-through-results.md).
