# Manage Earn & Loans

`client.finance` has OKX's earn products and the loans against crypto. The rates of savings and staking are public. The rest needs an API key: see [API Keys Setup](../api-keys.md).

| Section | Product |
|---|---|
| `finance.simple_earn` | Flexible savings, which are lent to borrowers |
| `finance.on_chain_earn` | Staking and DeFi products |
| `finance.eth_staking`, `finance.sol_staking` | ETH and SOL staking |
| `finance.stable_rewards` | Rewards for holding stablecoins |
| `finance.okusd` | OKUSD, bought with USDT |
| `finance.dual_investment` | Dual investment: a yield in exchange for buying or selling at a strike price |
| `finance.flexible_loan` | Loans against crypto collateral |

Most are only for the Global site: see [Sites & Coverage](../reference/sites-and-coverage.md#not-every-site-has-everything).

## Rates

```python
from typed_okx import OKX

async with OKX.new(public=True) as client:
  for rate in await client.finance.simple_earn.lending_rate_summary('USDT'):
    print(rate['ccy'], rate['avgRate'], rate['estRate'])

  for day in await client.finance.eth_staking.apy_history(7):
    print(day['ts'], day['rate'])
```

Rates are fractions: `0.1` is 10% a year. A few fields are percentages instead, and their documentation says so.

## Save And Redeem

```python
from typed_okx import OKX

async with OKX.new() as client:
  await client.finance.simple_earn.purchase_redeem(
    {'ccy': 'USDT', 'amt': '100', 'side': 'purchase', 'rate': '0.01'}
  )
  for balance in await client.finance.simple_earn.balance():
    print(balance['ccy'], balance['amt'], balance['earnings'])

  await client.finance.simple_earn.purchase_redeem(
    {'ccy': 'USDT', 'amt': '100', 'side': 'redempt'}
  )
```

`rate` is the lowest rate that you accept to lend at. The money comes from the funding account: [transfer it](manage-deposits-and-withdrawals.md#transfer-between-your-accounts) there first.

## On-Chain Products

```python
from typed_okx import OKX

async with OKX.new() as client:
  for offer in await client.finance.on_chain_earn.offers(ccy='DOT'):
    print(
      offer['productId'], offer['protocol'], offer['apy'], offer['term'], offer['state']
    )

  placed = await client.finance.on_chain_earn.purchase(
    product_id='101', invest_data=[{'ccy': 'DOT', 'amt': '10'}]
  )
  for order in await client.finance.on_chain_earn.orders_active():
    print(order['ordId'], order['state'], order['investData'])

  await client.finance.on_chain_earn.redeem(placed[0]['ordId'])
```

The products of several currencies can share a `productId`. A fixed-term product also needs `term`.

ETH and SOL staking are simpler: `purchase('1')`, `redeem('1')` and `balance()`.

## Dual Investment

Ask for a quote of a product, and accept it before `validUntil`:

```python
from typed_okx import OKX

async with OKX.new() as client:
  products = await client.finance.dual_investment.products(
    base_ccy='BTC', quote_ccy='USDT', opt_type='C'
  )
  product = products[0]
  quotes = await client.finance.dual_investment.quote(
    product_id=product['productId'],
    notional_sz='0.01',
    notional_ccy=product['notionalCcy'],
  )
  print(product['strike'], product['expTime'], quotes[0]['absYield'])
  order = await client.finance.dual_investment.trade(quotes[0]['quoteId'])
  print(await client.finance.dual_investment.order_status(order[0]['ordId']))
```

## Borrow Against Collateral

```python
from typed_okx import OKX

async with OKX.new() as client:
  loan = await client.finance.flexible_loan.borrow(
    {
      'loanData': {'ccy': 'USDT', 'amt': '100'},
      'collateralData': [{'ccy': 'BTC', 'amt': '0.01'}],
      'clOrdId': 'myloan1',
    }
  )
  order_id = loan[0]['ordId']
  for info in await client.finance.flexible_loan.loan_info(order_id):
    print(info['curLTV'], info['marginCallLTV'], info['liqLTV'])

  await client.finance.flexible_loan.repay(
    ord_id=order_id, ccy='USDT', amt='100', cl_ord_id='myrepayment1'
  )
```

`curLTV` is the value of the loan over that of its collateral. OKX liquidates the loan when it reaches `liqLTV`. `adjust_collateral` adds or removes collateral.

If one of these calls raises, check your balances and orders before repeating it: [it may have gone through](../reference/error-handling.md#was-my-order-placed).

## Not Tested Live

Nothing that moves funds was tested, nor anything of `stable_rewards`, `okusd` and `dual_investment`. They follow OKX's documentation. The fields of savings balances, earn orders and loans do too. **Start with a small amount.**
