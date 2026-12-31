# Trade With a Separate Key

A wallet can let another key trade for its account. Phoenix calls it the position authority. A
program then runs with that key, and the wallet's own key stays out of it.

| The key | |
| - | - |
| Can | Place and cancel orders, conditional and TWAP orders included; open isolated accounts and move collateral between your accounts |
| Cannot | Withdraw, or give the right to another key: the program answers `IncorrectAuthority` |
| Must be denied | Swapping the collateral: see below |

**A key that may swap can take the collateral.** Phoenix lets it swap at any price, even for
nothing, unless the account has a preference against that. New accounts have it. Many older ones
do not, so set it whenever you give the right, as below. The program then answers
`AuthPositionAuthoritySwapDisabled`, and only the wallet can allow swaps again.

The key can still lose the collateral by trading badly. If it leaks, take the right back at once.

## Give the Right

Make a key, and sign once with the wallet's:

```python
from solders.keypair import Keypair
from typed_phoenix import Phoenix

trading_key = Keypair()
print(trading_key.pubkey())
secret = str(trading_key)  # store it: it is PHOENIX_PRIVATE_KEY of the trading program

async with Phoenix.new() as wallet:  # built with the wallet's own key
  exchange = await wallet.exchange.get()
  accounts = wallet.contract.accounts
  signed = await wallet.transactions.sign([
    accounts.update_preferences(exchange, position_authority_swap=False),
    accounts.delegate(exchange, str(trading_key.pubkey())),
  ])
```

Save, send and follow it as in [Sign & Send Transactions](sign-and-send-transactions.md). Then send
the new key a little SOL: it pays the fees of what it signs. An account has one position authority,
so this replaces any earlier one.

## Trade With It

Give the client both the key and the wallet's address:

```bash
# .env
PHOENIX_PRIVATE_KEY="the_trading_key"
PHOENIX_AUTHORITY="the_wallets_address"
PHOENIX_RPC_URL="https://your-node.example"
```

```python
from decimal import Decimal
from typed_phoenix import Phoenix

async with Phoenix.new() as client:
  exchange = await client.exchange.get()
  order = client.contract.orders.place_limit(
    exchange, 'SOL', side='bid', price=Decimal('55.00'), size=Decimal('0.1')
  )
  signed = await client.transactions.sign(order)
```

Everything else is the same. If you forget `authority`, the client acts for the trading key's own
wallet, which has no account.

The API's order builders need the key's address twice: as the position authority and as the fee
payer.

## Take It Back

Each subaccount has its own position authority, and the key may have opened some. First the wallet
delegates cross margin to itself. Sign this alone, so that nothing else in the transaction can make
it fail. Once it has landed, the key can neither move collateral out of cross margin nor trade in
an account that it opens from then on.

```python
from typed_phoenix import Phoenix

async with Phoenix.new() as wallet:
  exchange = await wallet.exchange.get()
  address = wallet.credentials.authority
  assert address is not None
  delegate = wallet.contract.accounts.delegate(exchange, address)
  signed = await wallet.transactions.sign(delegate)
```

Send it, and wait until its receipt shows that it landed without an error. Then copy that to every
isolated account, in groups, since a transaction holds about 17:

```python
from typed_phoenix import Phoenix

async with Phoenix.new() as wallet:
  exchange = await wallet.exchange.get()
  address = wallet.credentials.authority
  assert address is not None
  state = await wallet.trader.state(address)
  sync = [
    wallet.contract.accounts.sync_from_parent(exchange, subaccount=index)
    for account in state['snapshot']['subaccounts']
    if (index := account['subaccountIndex']) != 0
  ]
  for start in range(0, len(sync), 15):
    signed = await wallet.transactions.sign(sync[start:start + 15])  # then send each one
```

The key can still trade in an isolated account until that one is synced. None of this cancels the
orders it left: cancel them too, in every account.

## Isolated Accounts

To let the key trade in an isolated account, `accounts.sync_from_parent(exchange, subaccount=1)`
copies the position authority of cross margin, and whether it may swap; or pass `subaccount=1` to
both `update_preferences` and `delegate`.

## What It Cannot Read

Any account can be read without a key. But `notifications` needs a login with the wallet itself,
which a trading key does not have.
