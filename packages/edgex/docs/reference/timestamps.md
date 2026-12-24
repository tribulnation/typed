# Timestamps

Every timestamp is a timezone-aware UTC `datetime`, in requests and responses alike. The client
converts to and from edgeX's epoch values.

## Responses

```python
from typed_edgex import EdgeX

async with EdgeX.new(public=True) as client:
  [btc] = await client.quote.ticker('30000001')
  print(btc['nextFundingTime'])  # datetime
  now = await client.meta.server_time()
  print(now['timeMillis'])  # datetime
```

edgeX sends `0` for a time that does not apply, such as `fundingTime` on a balance change that is
not funding. It arrives as 1 January 1970.

## Requests

Pass a timezone-aware `datetime`. Range starts are inclusive and ends exclusive, as the names
say:

```python
from datetime import datetime, timedelta, timezone
from typed_edgex import EdgeX

async with EdgeX.new(public=True) as client:
  end = datetime.now(timezone.utc)
  page = await client.funding.history(
    contract_id='30000001',
    filter_begin_time_inclusive=end - timedelta(days=1),
    filter_end_time_exclusive=end,
    filter_settlement_funding_rate=True,
  )
```

An order's `expireTime` is a `datetime` too, 22 days from now when you leave it out. So is a
withdrawal's `expireTime`, which you must set.

## Clock

Private requests are signed with your machine's time. Keep its clock in sync: compare it with
`client.meta.server_time()` if edgeX rejects your signatures.
