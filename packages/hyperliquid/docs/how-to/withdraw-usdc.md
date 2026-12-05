# Withdraw USDC

`client.exchange.withdraw3()` withdraws USDC from Hyperliquid to an address on Arbitrum. The
validators sign and send the bridge transfer; it takes a few minutes and carries a venue fee.

```python
from typed_hyperliquid import Hyperliquid

async with Hyperliquid.new() as client:
  await client.exchange.withdraw3(
    '10', destination='0xYourArbitrumAddress', signature_chain_id='0xa4b1'
  )
```

## Sign First, Send Later

`withdraw3()` signs and sends in one call. When you need a record of exactly what was sent
before sending it, for example to recover after a crash without withdrawing twice, sign
with `sign_withdraw3()`, store the result, then send it with `send_signed()`.

```python
import dataclasses
import json

from typed_hyperliquid import Hyperliquid
from typed_hyperliquid.exchange.core import SignedAction

async with Hyperliquid.new() as client:
  signed = client.exchange.sign_withdraw3(
    '10', destination='0xYourArbitrumAddress', signature_chain_id='0xa4b1'
  )
  stored = json.dumps(dataclasses.asdict(signed))  # persist this before sending

  await client.exchange.send_signed(SignedAction(**json.loads(stored)))
```

Signing makes no network call. `sign_withdraw3()` takes the same arguments as
`withdraw3()`, and `send_signed()` sends the stored action unchanged.

Sending the same signed action again cannot withdraw twice: Hyperliquid accepts each nonce
of a signer only once, so a repeat is refused. To find out whether a stored withdrawal went
through, look for a `withdraw` ledger entry with the same nonce:

```python
from datetime import datetime, timedelta, timezone

from typed_hyperliquid import Hyperliquid

nonce = 1767225600000  # the stored withdrawal's `nonce`

async with Hyperliquid.new(public=True) as client:
  updates = await client.info.user_non_funding_ledger_updates(
    user='0xYourAccountAddress',
    start_time=datetime.now(timezone.utc) - timedelta(days=1),
  )
  done = any(
    entry['delta']['type'] == 'withdraw' and entry['delta']['nonce'] == nonce
    for entry in updates
  )
```
