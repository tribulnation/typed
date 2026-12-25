# Place & Manage Orders

Writes need an agent key (see [Wallet & Agent Setup](../authenticated-setup.md)); a
read-only API key cannot place orders.

gTrade is non-custodial: orders and positions live in the chain's Diamond contract. A
write simulates the request and returns the order with an **unsigned EVM transaction**.
`client.transactions` signs it with the agent key and sends it through your node
(`rpc_url`); the agent pays the gas.

To trade without this API in between, see [Trade Through the Contract](trade-through-the-contract.md).

## First Trade Checklist

1. Register an agent and, for a separate agent, send its `delegationTx` from the master
   wallet ([Wallet & Agent Setup](../authenticated-setup.md)).
2. Send the agent a little ETH for gas.
3. From the master wallet, approve the Diamond to spend the collateral token, once, for at least
   the collateral you will trade (addresses below).
4. Prepare the order with `orders.create`.
5. Sign the returned transaction with `transactions.sign`, which refuses any contract but
   gTrade's but does not check the call. Send it with `transactions.send_signed` before it
   expires.
6. Report the hash with `orders.submit`.

```python
from typed_gtrade import GTrade

async with GTrade.new(public=True) as client:
  chain = await client.trading.system.chain()
  btc = await client.trading.markets.get('BTC/USD')
  usdc = next(c for c in btc['collaterals'] if c['symbol'] == 'USDC')
  print(chain['diamond'], usdc['address'], usdc['decimals'])  # spender, token, token decimals
```

`client.trading.account.get(trader)` shows each collateral's current `allowance`.

## Choose a Node

`rpc_url` is any JSON-RPC node of the client's chain. Public ones, such as
`https://arb1.arbitrum.io/rpc`, limit their rate: prefer your own or a hosted one. `httpx` logs the URL, with any key in it, at `INFO`:
silence it with `logging.getLogger('httpx').setLevel('WARNING')`.

## Place a Market Order

```python
from typed_gtrade import GTrade

async with GTrade.new(rpc_url='https://arb1.arbitrum.io/rpc', timeout=30) as client:
  prepared = await client.trading.orders.create({
    'market': 'BTC/USD', 'side': 'long', 'type': 'market',
    'size': '0.001', 'leverage': '10', 'collateral': 'USDC',
    'slippage': '0.5', 'clientId': 'my-order-1',
  })
  order, tx = prepared['order'], prepared['transaction']
  if order['status'] == 'prepared' and order['txHash'] is None and tx is not None:
    signed = await client.transactions.sign(tx)  # save it before sending: see "Retry Safely"
    tx_hash = await client.transactions.send_signed(signed)
    order = await client.trading.orders.submit(id=order['id'], tx_hash=tx_hash)
  print(order['id'], order['status'])
```

`size` is in the base asset, `slippage` in percent (default 1), and decimals can be passed
as `str` or `Decimal`, within the market's `sizePrecision` and `pricePrecision`.

The id is a prediction until the transaction lands, which `send_signed` does not wait for:
follow the order as [below](#track-an-order).

### Sign Without Calling the Node

`sign` reads the nonce and fee from the node, unless you pass both:

```python
from typed_gtrade import GTrade

async with GTrade.new(rpc_url='https://arb1.arbitrum.io/rpc') as client:
  nonce = await client.transactions.nonce()  # once, at start
  prepared = await client.trading.positions.close('987654')
  if prepared['transaction'] is not None:
    signed = await client.transactions.sign(prepared['transaction'], nonce=nonce, max_fee_per_gas=1_000_000_000)
    await client.transactions.send_signed(signed)
```

Add one after each successful send; use one process per key.
`max_fee_per_gas` is a limit in wei (here 1 gwei), not what you pay, but the agent needs
enough ETH to cover it. When the API gave no gas estimate, `sign` still asks the node.

## Retry Safely

A newly signed copy is a second order, and the API cannot know whether you sent the first:

1. Before sending, save the signed transaction and its nonce, which you read yourself. Keep
   every one you sign.
2. After an error or a restart, resend the latest (`SignedTransaction(raw=..., hash=...)`):
   it cannot run twice. Sign only if you saved none and, for a create or close, the order is
   `prepared` with no `txHash`.
3. If it is stuck (fee cap too low), sign a replacement only with the same nonce: at most one
   executes. If it expired, prepare it with a new `clientId` and sign with that nonce.
4. If a send answers "nonce too low", one with that nonce ran (`nonce()` proves nothing: it
   counts pending ones). Before repeating anything, look for each saved hash as
   `txHash` in `account.orders` and `account.order_history` or, for an update, check the
   order or position. Finding nothing proves nothing.

The same `clientId` returns the existing order. Other writes take none.

## Place a Limit or Stop Order

```python
from typed_gtrade import GTrade

async with GTrade.new() as client:
  prepared = await client.trading.orders.create({
    'market': 'ETH/USD', 'side': 'long', 'type': 'limit',
    'size': '0.5', 'price': '2500', 'leverage': '5', 'sl': '2300', 'tp': '3000',
  })
```

`price` is required for `limit` and `stop`: a `limit` long triggers when the price falls to
it, a `stop` long when it rises to it (the reverse for shorts). Sign, send and submit it as
above; the order rests on-chain as `open` once mined.

## Track an Order

```python
from typed_gtrade import GTrade

order_id = '123456'  # the order's id

async with GTrade.new() as client:
  order = await client.trading.orders.get(order_id)
  if order['status'] == 'filled' and order['fill'] is not None:
    print(order['fill']['price'], order['fill']['positionId'])
  elif order['status'] == 'rejected':
    print(order['reason'])  # 'SLIPPAGE', 'EXPOSURE_LIMITS', ...
```

Statuses run `prepared`, `pending` (market) or `open` (limit/stop), then `filled`,
`rejected`, `timed_out` or `canceled`; a prepared order never sent becomes `expired`.
A rejection after sending is a status with a `reason`, not an exception. If `submit`
answered before the receipt (status still `prepared`), find the order later by its `txHash`
in `account.orders(trader)` or `account.order_history(...)`. The `orders` channel in
[Listen To Live Streams](listen-to-live-streams.md) pushes every transition.

## Update or Cancel an Order

```python
from typed_gtrade import GTrade

order_id = '123456'  # a resting limit or stop order

async with GTrade.new() as client:
  updated = await client.trading.orders.update(order_id, price='2450', tp='3100')
  canceled = await client.trading.orders.cancel(order_id)
  if canceled['transaction'] is not None:
    ...  # sign and send it, as above
```

Both return a transaction to sign and send, with no `submit`. `update` changes a resting
order's price, stop loss, take profit or slippage; to change its size, cancel it and create
a new one. `cancel` cancels a resting order, or withdraws a prepared order never sent
(`transaction` is `None`); it cannot recall a sent transaction.

### Reclaim a Timed-Out Market Order

A `pending` market order cannot be canceled. If the oracle never fills it, its collateral
stays locked until you send the reclaim transaction. After the timeout
(about a minute), `cancel` returns it:

```python
from typed_gtrade import BadRequest, GTrade

order_id = '123456'  # a market order still pending

async with GTrade.new() as client:
  try:
    reclaim = await client.trading.orders.cancel(order_id)
    if reclaim['transaction'] is not None:
      ...  # sign and send it, as above
  except BadRequest as e:
    if e.code == 'ORDER_NOT_MODIFIABLE':  # too early
      print(e.args[2].get('details', {}).get('reclaimableAtBlock'))  # retry from this block
```

## Close or Update a Position

```python
from typed_gtrade import GTrade

async with GTrade.new() as client:
  partial = await client.trading.positions.close('987654', size='0.0005', slippage='0.5')
  sl_tp = await client.trading.positions.update('987654', sl='60000', tp='80000')
  margin = await client.trading.positions.update('987654', collateral={'action': 'add', 'amount': '50'})
  print(partial['order']['id'], sl_tp['position']['leverage'], margin['transaction']['to'])
```

`close` returns a close order, for `size` of the position or, without it, all of it:
sign, send and submit it like a create. `update` also changes
`leverage`; sign and send its transaction, with no `submit`.
