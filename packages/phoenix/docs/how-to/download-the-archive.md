# Download the Archive

Phoenix publishes files of past market data, by day (UTC) or by hour. They are public and need no key.

## Daily Files

```python
from datetime import date
from pathlib import Path
from typed_phoenix import Phoenix

day = date(2026, 12, 15)

async with Phoenix.new(public=True, timeout=60) as client:
  Path(f'trades-{day}.parquet').write_bytes(await client.history.trades(day))
```

Each call returns the bytes of a Parquet file, which any Parquet reader opens, such as
`polars.read_parquet`. They reach several megabytes, so give the client a longer `timeout`.

| Method | One file for | What it has |
| - | - | - |
| `history.trades(day)` | a day, all markets | Every fill |
| `history.candles_1m(day)` | a day, all markets | One-minute candles, of trades and of the mark price |
| `history.funding_rates(day)` | a day, all markets | Funding rates |
| `history.daily_markets(day)` | a day, all markets | Each market's configuration and its changes |
| `history.bbo(day, hour=...)` | an hour, all markets | Best bid and ask, and the depth around them |
| `history.market_state(day, hour=...)` | an hour, all markets | State of each market |
| `history.l2_book(asset_id=..., date=..., hour=...)` | an hour, one market | Order book |

`hour` is a string from `'00'` to `'23'`.

## Markets by Id

Files name a market by its asset id, because a symbol listed again gets a new one:

```python
from datetime import date
from typed_phoenix import Phoenix

async with Phoenix.new(public=True, timeout=60) as client:
  markets = await client.history.markets()
  asset_id = markets['by_symbol']['SOL'][-1]  # the last one is the current listing
  book = await client.history.l2_book(asset_id=asset_id, date=date(2026, 12, 15), hour='09')
```

## Check a File

`daily_manifest` and `book_manifest` list the files of a day with their size and checksum:

```python
from datetime import date
from hashlib import sha256
from typed_phoenix import Phoenix

day = date(2026, 12, 15)

async with Phoenix.new(public=True, timeout=60) as client:
  manifest = await client.history.daily_manifest(day)
  expected = next(file for file in manifest['files'] if file['dataset'] == 'funding_rates')
  content = await client.history.funding_rates(day)
  print(sha256(content).hexdigest() == expected['sha256'])
```

A published file is never replaced. `history.corrections()` lists the days that were corrected
later; it was empty when last checked.

A day that is not published yet raises an `ApiError`.
