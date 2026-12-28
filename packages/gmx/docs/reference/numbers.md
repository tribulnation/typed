# Numbers & Units

GMX counts in integers, and the client returns them as they are, as Python `int`s: nothing is
rounded and nothing is rescaled. Each field's docstring gives its unit.

| Kind of value | Unit |
| - | - |
| USD: sizes, fees, profit, open interest | Integer with 30 decimals: `10**30` is 1 USD |
| Token amounts | The token's smallest unit: `10**6` is 1 USDC, `10**18` is 1 WETH |
| GM and GLV token amounts | 18 decimals |
| Prices | USD, in one of [two formats](#two-price-formats) |
| Execution fees | Wei of the chain's native token |
| Leverage, price changes, slippage | Basis points: 100 is 1%, and a leverage of `50000` is 5x |
| Fractions and factors | 30 decimals: `10**30` is 100% |

A token's decimals are in `api.tokens.list()`. The same token can have other decimals on another
chain.

Some calls return plain numbers, already in USD or tokens:

| Call | Type |
| - | - |
| `api.markets.book`, `api.markets.candles`, `api.prices.ohlcv` | `Decimal` |
| `streams.book`, `streams.trades`, `streams.candles`, `streams.market_candles` | `Decimal` |
| `oracle.candles`, `api.pairs`, `api.apy`, `api.yields.gm_pools` | `float` |

## Two Price Formats

| | 30-decimal price | Contract price |
| - | - | - |
| Means | USD per **whole** token, 30 decimals | USD per **smallest unit** of the token, 30 decimals |
| ETH (18 decimals) at 1,595.91 USD | `1595910000000000000000000000000000` | `1595910000000000` |
| BTC (8 decimals) at 49,688.56 USD | `49688560000000000000000000000000000` | `496885600000000000000000000` |
| Where | `api.markets.tickers`, `api.prices.tickers`, `api.positions`, `streams.prices`; what the `api.orders.txns.prepare` calls take, and their `estimates` | `api.orders.list` and `get`, `api.trades`, `client.oracle`, `client.contracts`, most prices in `client.indexer`; what `client.sign` takes, and the `payload` of a quote |

A contract price is the 30-decimal price divided by `10**decimals`, where the decimals are those of
the token that is priced. For an order's prices that is the market's **index token**:

```python
from decimal import Decimal

def to_contract(price: int, decimals: int) -> int:
  """A 30-decimal price in the contract format."""
  return price // 10**decimals

def from_contract(price: int, decimals: int) -> int:
  """A contract price with 30 decimals."""
  return price * 10**decimals

def to_usd(price: int) -> Decimal:
  """A 30-decimal price or amount in USD."""
  return Decimal(price) / 10**30

eth = 1595910600044824  # from client.oracle.tickers()
print(to_usd(from_contract(eth, 18)))  # 1595.910600044824
print(to_contract(1595910600044824000000000000000000, 18) == eth)  # True
```

**An `orders.get` price is in the contract format, and `prepare_edit` takes 30 decimals.** GMX does
not refuse an unconverted price: for ETH it is off by a factor of 10^18. The one exception is the
trigger price of a limit swap: it is the price of one token in the other, with 30 decimals.

To find the decimals of a market's index token:

```python
from typed_gmx import GMX

async with GMX.new(public=True) as client:
  decimals = {t['address']: t['decimals'] for t in await client.api.tokens.list()}
  index_decimals = {
    m['marketTokenAddress']: decimals[m['indexTokenAddress']]
    for m in await client.api.markets.list()
    if not m['isSpotOnly']
  }
```

Compute with `int` or `Decimal` for orders and accounting. Dividing an `int` by `10**30`, as many
examples here do, gives a `float`: fine to print, not to add up.

## Rates

Funding and borrowing rates differ by call in their period, their sign and their unit:

| Call | Period | Unit | Sign of funding |
| - | - | - | - |
| `api.markets.tickers` | Per hour | Fraction, 30 decimals | Per side, **negative** when that side pays |
| `api.rates`, `indexer.resolvers.markets_net_rates_by_period` | Per second | Fraction, 30 decimals | Per side, **negative** when that side pays |
| `api.markets.values`, `api.markets.info` | Per second | Fraction, 30 decimals | None: `longsPayShorts` says who pays `fundingFactorPerSecond` |
| `oracle.markets.info` | Per year | Fraction, 30 decimals | Per side, **positive** when that side pays |
| `api.pairs.list` | Per hour | Percent, `float` | One rate, positive when longs pay shorts |

Borrowing is always a cost, given as a positive number. Net rates are both together, with the sign of
their call's funding.

The same moment of one market, where shorts paid longs:

| Call | Field | Value | Per hour |
| - | - | - | - |
| `api.markets.tickers` | `fundingRateShort` | `-16815666283741010314242000` | -0.00168% |
| `api.rates` | `fundingRateShort` | `-4671018412150280642845` | -0.00168% |
| `api.markets.values` | `fundingFactorPerSecond`, `longsPayShorts` false | `4671018412150280642845` | 0.00168% paid by shorts |
| `oracle.markets.info` | `fundingRateShort` | `147305236645571250352759920000` | 0.00168% paid by shorts |
| `api.pairs.list` | `funding_rate` | `-0.001681566628374101` | -0.00168% |

What one side pays and the other receives can differ, since their sizes do.

Yields are per year. `api.apy` and `api.yields.gm_pools` give fractions (`0.05` is 5%);
`api.incentives.usdg_merkl_apr` gives percent (`7.8` is 7.8%).

## Special Values

- A `sizeDeltaUsd` of `2**256 - 1` closes the whole position **only in a take-profit or stop-loss**
  (`orderType` 5 and 6). GMX cancels a market decrease larger than the position: give it the exact
  size, the position's `sizeInUsd`.
- No price limit is an `acceptablePrice` of 0 for an order that sells (open short, close long), and
  a huge number, such as `2**256 - 1`, for one that buys (open long, close short). The other way
  round, the order can never fill.
- An allowance of `2**256 - 1` is unlimited.

## In Requests

Pass amounts as `int`, never as `float`. Indexer filters and calculated queries that take a large
number want it as text: `{'sizeDeltaUsd': {'_gte': str(1000 * 10**30)}}`.
