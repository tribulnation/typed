# Trade With a Subaccount

An account can let another wallet manage its orders. The subaccount signs `express` orders for the
account: the account's tokens pay for them, and its positions change. So a bot can run without the
account's key.

## Approve It Once

The account signs an approval, with an expiry and a number of actions. It is sent along with the
subaccount's first new order, so signing it costs nothing:

```python
from datetime import datetime, timedelta, timezone
from typed_gmx import GMX

subaccount = '0x...'

async with GMX.new(chain='arbitrum-sepolia') as main:  # the account's own key
  status = await main.api.subaccounts.status(
    account=main.address, subaccount_address=subaccount
  )
  approval = main.sign_approval(
    subaccount,
    should_add=not status['active'],
    expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    max_allowed_count=status['currentActionsCount'] + 100,  # 100 more actions
    nonce=status['approvalNonce'],
    revocation_counter=status['revocationCounter'],
  )
```

`max_allowed_count` is a total that includes the actions already done. Give `approval` to the
subaccount's process: it is a plain `dict`, and it lets that wallet trade for the account.

## First Order

The subaccount quotes and builds its order as in
[Place Orders](place-orders.md#quote-bound-sign-submit), with the account's address as `from` and
`receiver`. Only `sign` changes, with `delegation`:

```python
from typed_gmx import GMX
from typed_gmx.core.message import RelayFee
from typed_gmx.schemas import CreateOrderParams, SubaccountApproval

async def first_order(
  bot: GMX,  # built with the subaccount's key
  account: str,
  approval: SubaccountApproval,
  order: CreateOrderParams,
  fee: RelayFee,
  oracle_tokens: list[str],
):
  signed = bot.sign(
    {'createOrderParamsList': [order]},
    fee=fee,
    oracle_tokens=oracle_tokens,
    delayed=False,
    delegation={'account': account, 'approval': approval},
  )
  return await bot.api.orders.txns.submit(signed)
```

To have the quote count the approval, pass `prepare` both `subaccountAddress` and
`subaccountApproval`.

## Later Orders

The contracts take an approval **once**, and refuse it a second time. When the first order is on chain
(`created` or `executed`), leave `approval` out:

```python
from typed_gmx import GMX
from typed_gmx.core.message import RelayFee
from typed_gmx.schemas import CreateOrderParams

def sign_later(
  bot: GMX, account: str, order: CreateOrderParams, fee: RelayFee, oracle_tokens: list[str]
):
  return bot.sign(
    {'createOrderParamsList': [order]},
    fee=fee,
    oracle_tokens=oracle_tokens,
    delayed=False,
    delegation={'account': account},
  )
```

In `prepare`, leave out `subaccountAddress` and `subaccountApproval` from then on.

If the first order never reached the chain (`relay_failed`), its approval was not used: send it with
the next one.

A subaccount can request [delayed edits and cancels](edit-and-cancel-orders.md) only once its
approval is on chain, and a new order is what puts it there. GMX refuses an approval that comes with
such a change.

## Check and Remove

```python
from typed_gmx import GMX

account, subaccount = '0x...', '0x...'

async with GMX.new(chain='arbitrum-sepolia', public=True) as client:
  status = await client.api.subaccounts.status(account=account, subaccount_address=subaccount)
  print(status['active'], status['expiresAt'], status['remainingActions'])

  transaction = await client.contracts.subaccount_router.remove_subaccount(subaccount)
```

`active` alone is not enough: the expiry and the remaining actions count too. The account itself
sends the removal: sign and send it with `client.transactions`, on a client with the account's key
and [your node](../reference/chains.md#your-node). A change that the subaccount already requested
still takes effect.
