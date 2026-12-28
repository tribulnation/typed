# Deposit & Withdraw

A GMX Account is a balance that GMX's contracts hold for your address on the client's chain. It is
funded from other chains, and withdrawn to them, through a bridge. `client.sign` does not use it:
its orders pay from the wallet itself, as in [Place Orders](place-orders.md).

GMX prepares both transfers. Nothing here checks them for you.

## Deposit

```python
from typed_gmx import GMX

async with GMX.new() as client:
  deposit = await client.api.gmx_account.prepare_deposit({
    'srcChainId': 8453,  # from Base
    'account': client.address,
    'tokenSymbol': 'USDC',
    'amount': 5 * 10**6,
  })
  print(deposit['payload']['to'], deposit['payload']['value'], deposit['nativeFee'])
```

`payload` is a transaction for the **source** chain: approve `payload['to']` to spend the token
there, then send it with your wallet library. `client.transactions` does not sign it.

- **It sets no minimum for what arrives.** The bridge can deliver less than `amount`.
- `amount` is in the token's smallest unit on the source chain: USDC has 18 decimals on BNB Chain
  and 6 elsewhere.
- `nativeFee`, the bridge fee, is already in `value`.
- Not every pair of chain and token can be deposited: GMX refuses the others with an error.

## Withdraw

A withdrawal is a message that the account signs (EIP-712) and GMX relays. `client.sign` is only
for orders, so sign it with your own code:

```python
import json
from pathlib import Path
from eth_abi.abi import encode
from typed_gmx import GMX
from typed_gmx.schemas import BridgeOut

BASE, BASE_ENDPOINT = 8453, 30184  # chain id, and LayerZero's own id for the chain
max_fee = 2 * 10**6  # 2 USDC

bridge_out: BridgeOut = {
  'token': '0xaf88d065e77c8cC2239327C5EDb3A432268e5831',  # USDC, on Arbitrum
  'amount': 5 * 10**6,
  'minAmountOut': 4_975_000,  # the least to receive: set your own
  'provider': '0xe8CDF27AcD73a434D661C84887215F7598e7d0d3',  # Stargate's USDC pool, on Arbitrum
  'data': '0x' + encode(['uint32'], [BASE_ENDPOINT]).hex(),
}

async with GMX.new() as client:
  prepared = await client.api.gmx_account.prepare_withdraw(
    BASE, account=client.address, bridge_out_params=bridge_out
  )
  payload = prepared['payload']
  message, fee = payload['typedData']['message'], payload['relayParams']['fee']
  asked = {'account': client.address, **bridge_out}
  for name, value in asked.items():
    if str(message[name]).lower() != str(value).lower():
      raise RuntimeError(f'{name} is not what was asked for')
  if fee['feeToken'] != bridge_out['token'] or int(fee['feeAmount']) > max_fee:
    raise RuntimeError('The relay fee is over the limit')
  if int(message['bridgeFeeAmount']) > 0:
    raise RuntimeError('There is a bridge fee on top')

  signature = client.wallet.sign_typed_data(full_message=dict(payload['typedData'])).signature
  # Before sending: without these you cannot send it again, or learn what became of it.
  saved = {'payload': payload, 'bridgeOut': bridge_out, 'signature': signature.hex()}
  Path(f'{prepared["requestId"]}.json').write_text(json.dumps(saved))
  result = await client.api.gmx_account.submit_withdraw(
    request_id=prepared['requestId'],
    src_chain_id=BASE,
    account=client.address,
    bridge_out_params=bridge_out,
    signature='0x' + signature.hex().removeprefix('0x'),
    relay_params_payload=payload['relayParams'],
    relayer_fee_token_address=payload['gasPaymentParams']['relayerFeeTokenAddress'],
    relayer_fee_amount=payload['gasPaymentParams']['relayerFeeAmount'],
  )
  print(result['status'])
```

- The message holds only a **hash** of `relayParams`, where the relay fee, the deadline and any
  external calls are. The check above reads the fee that GMX states. To be sure that it is the one
  you sign, hash `relayParams` yourself (the keccak of its ABI encoding) and compare.
- GMX prepares a withdrawal without looking at the balance.

## Follow a Withdrawal

```python
from typed_gmx import GMX

request_id = '...'

async with GMX.new(public=True) as client:
  status = await client.api.gmx_account.withdraw_status(request_id)
  print(status['status'], status.get('txHash'), status.get('error'))
```

### When the Outcome Is Unknown

Only on the **first** submission do `BadRequest`, `AuthError` and `RateLimited` mean that the
withdrawal was refused. After any other error, or a status of `relay_unknown`, `relay_failed` or
`relay_reverted`, it may have executed or may still do so, and signing another one could withdraw
twice:

1. Send the **same** signed body again, to the same host, until the deadline in `relayParams`. It
   cannot execute twice. No error of a resend, and no `relay_failed` either, says what became of the
   first.
2. No failed or unknown status proves that it did not execute, not even after the deadline: only the
   next step does.
3. Once a block's timestamp is past the deadline, read `digests(bytes32)` on the contract in
   `relayRouterAddress`, with the EIP-712 hash of the message you signed. Read it on the client's
   chain (here Arbitrum), not on the `chainId` of the signed domain, which is the other chain. An
   empty answer (`0x`) is not `false`: it means the wrong chain or address. This client has no method
   for it. **Only if it returns `false`** did the withdrawal not execute, and a new one is safe.

GMX states the rule under
[503 Service Unavailable](https://docs.gmx.io/docs/api/troubleshooting/#503-service-unavailable).
