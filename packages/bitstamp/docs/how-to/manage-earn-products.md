# Manage Earn Products

Staking and lending. Needs credentials, see [API Keys Setup](../api-keys.md).

The calls on this page have never been run on a real account.

## List Your Subscriptions

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  for subscription in await client.earn.subscriptions():
    print(subscription['currency'], subscription['type'], subscription['term'])
    print(subscription['amount'], subscription['amount_earned'])
    print(subscription['available_amount'])
```

`available_amount` is the part of `amount` that you can take out now.

## Subscribe

```python
from decimal import Decimal
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  await client.earn.subscribe(
    'ETH',
    earn_type='STAKING',
    earn_term='FLEXIBLE',
    amount=Decimal('0.1'),
  )
```

- `earn_type` is `STAKING` or `LENDING`, and `earn_term` is `FLEXIBLE` or `FIXED`.
- `amount` is a `Decimal`, in the currency you subscribe.
- The call returns nothing. If it does not raise, Bitstamp accepted it.

A `BadRequest` says why Bitstamp refused it, in its `code`:

| Code | Reason |
|---|---|
| `API5001` | The amount is too low |
| `API5002` | The amount is too high |
| `API5003` | The amount has too many decimals |
| `API5004` | Bitstamp does not support the operation |

## Unsubscribe

```python
from decimal import Decimal
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  await client.earn.unsubscribe(
    'ETH',
    earn_type='STAKING',
    earn_term='FLEXIBLE',
    amount=Decimal('0.1'),
  )
```

You can take out at most `available_amount`. If the staked balance is not enough, it raises
`BadRequest` with code `API5012`.

## After An Uncertain Error

After a `NetworkError`, a `ValidationError` or an `ApiError` other than `BadRequest`,
`AuthError` or `RateLimited`, the request may have worked. Repeating it may subscribe or
unsubscribe the amount twice. Check the history first, or compare `amount` in your
subscriptions.

## Earn History

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  history = await client.earn.transactions(currency='ETH', quote_currency='USD')
  for event in history:
    print(event['datetime'], event['type'], event.get('amount'), event.get('value'))
```

It has your subscriptions, rewards and changes of settings. `value` is the amount in
`quote_currency`. For a long history, use `transactions_paged`, see
[Paginate Through Results](paginate-through-results.md).

## Opt In Or Out

```python
from typed_bitstamp import Bitstamp

async with Bitstamp.new() as client:
  await client.earn.update_subscription_setting('OPT_IN', currency='ADA', earn_type='STAKING')
```

Bitstamp only supports this for staking. Code `API5008` means that you had already opted in,
and `API5009` that you had not.
