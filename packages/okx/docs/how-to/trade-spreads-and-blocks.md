# Trade Spreads & Blocks

`client.spread` trades two instruments at once, on order books of their own. `client.block` negotiates large trades with market makers. Market data is public. The rest needs [an API key](../api-keys.md), with the Trade permission for orders and quotes.

OKX only documents both for the Global site.

## Spread Market Data

```python
from typed_okx import OKX

async with OKX.new(public=True) as client:
  for spread in await client.spread.spreads(base_ccy='BTC'):
    print(spread['sprdId'], [(leg['instId'], leg['side']) for leg in spread['legs']])

  book = await client.spread.books('BTC-USDT_BTC-USDT-SWAP', sz=5)
  print(book[0]['bids'], book[0]['asks'])
```

The `side` of each leg is that of buying the spread. The price is a difference, so it can be negative.

## Spread Orders

```python
from typed_okx import OKX

async with OKX.new() as client:
  placed = await client.spread.place_order(
    {
      'sprdId': 'BTC-USDT_BTC-USDT-SWAP',
      'side': 'buy',
      'ordType': 'post_only',
      'px': '-50',
      'sz': '0.01',
      'clOrdId': 'myspread1',
    }
  )
  order_id = placed[0]['ordId']
  order = (await client.spread.order(ord_id=order_id))[0]
  print(order['state'], order['accFillSz'], order['pendingSettleSz'])

  await client.spread.amend_order({'ordId': order_id, 'newPx': '-60'})
  await client.spread.cancel_order({'ordId': order_id})
```

- `sz` is in base currency, or in USD for inverse spreads.
- A fill settles after it is matched, and can still be rejected. Until then it is in `pendingSettleSz`.
- `mass_cancel` cancels every order, and `cancel_all_after` does it if you disconnect.

These four also work over WebSocket, with the same arguments:

```python
from typed_okx import OKX

async with OKX.new() as client:
  await client.spread.mass_cancel('BTC-USDT_BTC-USDT-SWAP', transport='ws')
```

## Block Trades

You send a request for quote (RFQ) to some market makers, and execute one of their quotes. It takes at least 100,000 USD in the trading account, and an account mode other than spot.

```python
from typed_okx import OKX

async with OKX.new() as client:
  makers = await client.block.counterparties()
  created = await client.block.create_rfq(
    [maker['traderCode'] for maker in makers[:5]],
    legs=[
      {'instId': 'BTC-USDT', 'side': 'buy', 'sz': '10'},
      {'instId': 'BTC-USDT-SWAP', 'side': 'sell', 'sz': '1000'},
    ],
    cl_rfq_id='myrfq1',
  )
  rfq_id = created[0]['rfqId']

  for quote in await client.block.quotes(rfq_id=rfq_id, state='active'):
    print(quote['quoteId'], quote['quoteSide'], [leg['px'] for leg in quote['legs']])
```

`sz` is in contracts for derivatives. When you like a quote, execute it:

```python
from typed_okx import OKX

async with OKX.new() as client:
  trade = await client.block.execute_quote(
    rfq_id='your_rfq_id', quote_id='your_quote_id'
  )
  print(trade[0]['blockTdId'])
```

A quote with `quoteSide` `buy` executes each leg on the side that it has in the RFQ, and `sell` on the opposite one.

If the call raises, look for your `rfq_id` in `trades` before executing the quote again: [the trade may have gone through](../reference/error-handling.md#was-my-order-placed).

`cancel_rfq` withdraws the request, and `trades` lists your block trades. In demo trading, the only market maker is `WAGMI`.

Market makers answer with `create_quote`. They also have `set_maker_instrument_settings`, `set_mmp_config` for market maker protection, and `cancel_all_after`.

## Public Block Trades

```python
from typed_okx import OKX

async with OKX.new(public=True) as client:
  for trade in await client.block.public_structure_trades(limit=10):
    print(
      trade['cTime'], [(leg['instId'], leg['sz'], leg['px']) for leg in trade['legs']]
    )
```

OKX publishes them 15 minutes after the trade. To follow quotes, orders and trades as they happen, see [Listen To Live Streams](listen-to-live-streams.md#spreads-blocks-and-bots).

## Not Tested Live

Only the market data of both, and the reads of counterparties, RFQs, quotes and block trades were tested. Those of RFQs, quotes and trades returned no rows. The orders, RFQs and quotes follow OKX's documentation.
