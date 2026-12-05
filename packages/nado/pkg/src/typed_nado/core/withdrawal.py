"""Sign-only withdrawals: a withdrawal signed into the exact execute the gateway will
receive, kept apart from sending it so a caller can persist it first."""

from typing_extensions import Any, Literal, Mapping
from dataclasses import dataclass
import json

from .exc import BadRequest
from .signing import TX_STRUCTS, Signer

WithdrawalKind = Literal['withdraw_collateral', 'withdraw_collateral_v2']
"""The execute a signed withdrawal is sent as."""


@dataclass(frozen=True, kw_only=True)
class SignedWithdrawal:
  """One signed withdrawal, ready to send unchanged. Holds no secret.

  Every field is a plain JSON value, so
  `SignedWithdrawal(**json.loads(json.dumps(dataclasses.asdict(signed))))` rebuilds it
  exactly.

  Reconciling: the venue accepts each sequential `tx_nonce` of a wallet once, so `nonce`
  (with the owner, `sender[:42]`) names this withdrawal. While the wallet's `tx_nonce`
  (`gateway.nonces`) still equals `nonce`, it has not executed and sending it again is safe;
  once the wallet's `tx_nonce` is past it, the nonce is spent, and the archive's
  `withdraw_collateral` events of `sender` show whether it was spent by this withdrawal
  (same `nonce` and `signature`).
  """

  kind: WithdrawalKind
  """The execute it is sent as."""
  payload: str
  """The exact JSON the gateway receives: the `POST /execute` body, or the gateway
  WebSocket frame (`{"withdraw_collateral": {"tx": ..., "signature": ...}}`)."""
  sender: str
  """Withdrawing subaccount, `bytes32` hex: the owner address followed by the
  subaccount name."""
  nonce: str
  """The owner wallet's sequential `tx_nonce` this withdrawal consumes."""
  digest: str
  """EIP-712 hash of the signed `tx`, `0x`-prefixed. Computed locally: the venue does not
  index withdrawals by it, but it identifies exactly what was signed."""
  signature: str
  """EIP-712 signature of `tx`, `0x`-prefixed, as sent."""


def sign_withdrawal(
  kind: WithdrawalKind, values: Mapping[str, Any], signer: Signer
) -> SignedWithdrawal:
  """Sign one withdrawal execute body into a `SignedWithdrawal`. Sends nothing.

  Args:
    kind: The execute.
    values: Its wire values (`{"tx": {...}, "spot_leverage": ..., ...}`); `tx.nonce` must
      be set, `tx.sender` defaults to the client's subaccount.
    signer: The client's signer.

  Raises:
    BadRequest: `tx` or its `nonce` is missing, or a signed field does not fit its type.
  """
  tx = values.get('tx')
  if not isinstance(tx, Mapping):
    raise BadRequest(f'{kind}.tx is required')
  if tx.get('nonce') is None:
    raise BadRequest(
      f"{kind}.tx.nonce is required to sign alone: pass the owner's `tx_nonce`"
      ' from `gateway.nonces`'
    )
  primary = TX_STRUCTS[kind]
  wire, signature, digest = signer.sign(primary, signer.with_defaults(primary, tx))
  body = {**values, 'tx': wire, 'signature': signature}
  return SignedWithdrawal(
    kind=kind,
    payload=json.dumps({kind: body}, separators=(',', ':')),
    sender=wire['sender'],
    nonce=str(wire['nonce']),
    digest=digest,
    signature=signature,
  )
