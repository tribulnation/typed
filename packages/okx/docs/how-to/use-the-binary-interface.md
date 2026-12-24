# Use The Binary Interface

OKX also offers market data and orders in Simple Binary Encoding (SBE), a compact format. The client reads and writes it for you, so results are typed like all others.

- It only exists on the Global and Türkiye sites. An EEA or US account cannot use it: calls raise an `ApiError` for HTTP status 404.
- Everything but `client.sbe.books` needs an API key, market data included.
- Instruments are named by a number, `instIdCode`, and not by `instId`.

## Find An Instrument's Code

```python
from typed_okx import OKX

async with OKX.new(public=True) as client:
  instrument = (await client.public.instruments('SPOT', inst_id='BTC-USDT'))[0]
  print(instrument['instIdCode'])
```

The code changes if OKX delists an instrument and lists it again.

## Order Book

```python
from typed_okx import OKX

async with OKX.new(public=True) as client:
  book = await client.sbe.books(3)
  print(book['tsUs'], book['bids'][0]['px'], book['asks'][0]['px'])
```

It has 400 levels per side. OKX makes a new one about every 500 milliseconds, and allows 10 requests per 10 seconds for each instrument.

## Streams

| Stream | Content | Fee tier |
|---|---|---|
| `streams.sbe.bbo` | Best bid and ask | Any |
| `streams.sbe.books` | Changes of the order book | VIP4, or VIP1 in demo |
| `streams.sbe.books_elp` | The same, with orders of the Enhanced Liquidity Program. OKX does not document it, and it may not be available | Unknown |
| `streams.sbe.trades` | Trades | VIP4, or VIP1 in demo |
| `streams.sbe.orders` | Your orders | Not stated |
| `streams.sbe.fills` | Your fills | VIP4 |

```python
from typed_okx import OKX

async with OKX.new() as client:
  async with client.streams.sbe.bbo(3) as quotes:
    async for quote in quotes:
      print(quote['tsUs'], quote['bidPx'], quote['askPx'])
```

Each message is one event, without `arg` or `data`. Only one `streams.sbe.orders` can be open at a time in a client: its messages do not say which `inst_type` they were for, so a second one raises `RuntimeError`.

## Keep An Order Book

`streams.sbe.books` sends no initial book. Subscribe first, then get it from `sbe.books`:

```python
from decimal import Decimal

from typed_okx import OKX

async with OKX.new() as client:
  async with client.streams.sbe.books(3) as changes:
    messages = aiter(changes)
    change = await anext(messages)
    book = await client.sbe.books(3)
    while book['seqId'] < change['prevSeqId']:
      book = await client.sbe.books(3)
    bids: dict[Decimal, Decimal] = {level['px']: level['sz'] for level in book['bids']}
    last = book['seqId']

    while change['seqId'] <= last:  # already in the book
      change = await anext(messages)
    last = min(last, change['prevSeqId'])  # the first one can start before the book
    while change['prevSeqId'] == last:
      if 'bids' in change:
        for level in change['bids']:
          if level['sz'] == 0:
            bids.pop(level['px'], None)
          else:
            bids[level['px']] = level['sz']
      last = change['seqId']
      print(max(bids), bids[max(bids)])
      change = await anext(messages)
```

Do the same with `asks`. The loop ends when a message was lost: start again. A message without `bids` and `asks` only changes the number of decimals, which the client already applies, but it counts in the sequence.

## Orders

```python
from decimal import Decimal

from typed_okx import OKX
from typed_okx.sbe.trade.schemas import SbeOrderRequest

order: SbeOrderRequest = {
  'instIdCode': 3,
  'side': 'BUY',
  'ordType': 'POST_ONLY',
  'tdMode': 'CASH',
  'sz': Decimal('0.001'),
  'px': Decimal('40000'),
  'clOrdId': 12345,
}

async with OKX.new() as client:
  await client.sbe.trade.place_order(order)
  await client.sbe.trade.cancel_order({'instIdCode': 3, 'clOrdId': 12345})
```

`client.sbe.trade` also has `amend_order`, and `place_orders`, `amend_orders` and `cancel_orders` for up to 20 orders. Compared with [`client.trade`](place-and-manage-orders.md):

- Every order has a price: `LIMIT`, `IOC`, `POST_ONLY`, `MMP_AND_POST_ONLY` or `RPI`. There are no market orders.
- Only the `CASH` and `CROSS` trade modes exist.
- `ordId`, `clOrdId` and `reqId` are integers, and so are `code` and `sCode`.
- The deadline is `exp_time_us`.
- A price or size with too many digits to encode raises `BadRequest`, and nothing is sent.

Refused orders raise as usual. OKX may leave `code` out of the reply when amending or canceling, without saying what that means. The call then returns normally, so check `msg` and the `sCode` of each result, or query the order.

## Absent Values

A field without a value is missing from the result, and is never an empty string. Read it with `.get(...)`:

```python
from typed_okx import OKX

async with OKX.new() as client:
  async with client.streams.sbe.orders() as orders:
    async for order in orders:
      print(order['ordId'], order['state'], order.get('avgPx'))
```

## Not Tested Live

Only `sbe.books` was tested on the exchange. The streams and the orders follow the message layouts that OKX publishes, and no real message was received. Try them in demo trading first.
