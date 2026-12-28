# Numbers & Units

Prices, sizes and amounts are `Decimal`, read exactly as Phoenix sent them. Pass `Decimal` in
requests too: the builders of `client.contract` raise `TypeError` for a `float`.

## Whole Units

On the chain, everything is a whole number. Some replies carry those as they are, as `int`:

| Unit | Worth | Seen in |
| - | - | - |
| Quote lot | A millionth of a USDC | `collateral` in `trader.state` |
| Base lot | 10 to the power of minus `baseLotsDecimals`, in units of the asset | `basePositionLots`, `sizeRemainingLots` |
| Tick | Depends on the market, below | `priceTicks`, `*_in_ticks` |
| Atom | The smallest unit of a token | `amount` in the collateral histories, `*_atoms` |

Their docstrings say so. Two names mislead: `baseLotsDelta` and the other `baseLots*` and
`virtualQuoteLots*` fields of a trade are already in units of the asset and in USD.

```python
from decimal import Decimal
from typed_phoenix import Phoenix

wallet = '...'  # any wallet's address

async with Phoenix.new(public=True) as client:
  decimals = {
    market['symbol']: market['baseLotsDecimals'] for market in await client.exchange.markets()
  }
  state = await client.trader.state(wallet)
  for account in state['snapshot']['subaccounts']:
    print('USDC', Decimal(account['collateral']).scaleb(-6))
    for position in account.get('positions', []):
      size = Decimal(position['basePositionLots']).scaleb(-decimals[position['symbol']])
      print(position['symbol'], f'{size:f}')  # `:f` prints 300, not 3E+2
```

## Round a Price or a Size

`client.contract` refuses a price that is not on a tick, or a size that is not a whole number of
lots. Round them yourself, in the direction you want:

```python
from decimal import ROUND_FLOOR, Decimal
from typed_phoenix import Phoenix

async with Phoenix.new(public=True) as client:
  market = await client.exchange.market('SOL')
  tick = Decimal(market['tickSize']).scaleb(market['baseLotsDecimals'] - 6)
  lot = Decimal(1).scaleb(-market['baseLotsDecimals'])
  print(tick, lot)

  price = (Decimal('55.0371') / tick).to_integral_value(ROUND_FLOOR) * tick
  size = (Decimal('0.1234') / lot).to_integral_value(ROUND_FLOOR) * lot
```

## Rates and Fees

- `takerFee` and `makerFee` of a market are fractions: `0.00035` is 0.035%.
- Funding rates are in percent per hour: `current_funding_rate` in `latest_stats`, and
  `fundingRatePercentage` in `funding_rate_history`.
- `annualized_funding_rate` is the rate of the current hour times 8,760, the hours of a year. It is
  not compounded, and not an average of past hours.
- Names that end in `_bps` are in hundredths of a percent.

## Signs

- In `exchange.fills`, `baseQty` is positive when the taker bought.
- In `trader.trades_v2`, `baseLotsDelta` is negative when the trader sold.
- Fill prices can carry rounding noise from Phoenix, such as `676.1500000000001`. Round them before
  you compare one with the price of its order.
- A position's size is negative when short.
- `side` is `bid` to buy and `ask` to sell.
