"""`SignedWithdrawal`: a withdrawal signed ahead of sending, to persist before it goes out."""

from typing_extensions import Any
from dataclasses import dataclass
import json

from .networks import NetworkCode


@dataclass(frozen=True, kw_only=True)
class SignedWithdrawal:
  """A signed `withdraw` request, ready to send as is: `exchange.sign_withdraw` builds it,
  `exchange.send_signed` sends it.

  Every field is plain JSON, so `SignedWithdrawal(**json.loads(json.dumps(asdict(signed))))`
  rebuilds it exactly. It holds no secret: the body carries only the public key and the
  signature, and the venue needs nothing else to authenticate it.

  The venue assigns a withdrawal no id and takes no client id, so it cannot be looked up by
  anything in this object. It enforces two things that help reconcile instead:

  - it refuses a request whose `ts` is more than 60 s from its clock, so a signed withdrawal
    that was not sent within about a minute of `ts` can never execute;
  - it refuses a `signature` it has already seen (for about 125 s, which covers that window),
    so sending the same object twice executes it at most once.

  To tell whether one that was sent executed, look for a `withdrawal` with the same
  destination (`to`), asset and amount (in token units there) created at or after `ts` in
  `user.get_transfer_history`.
  """

  network: NetworkCode
  """Network the request is signed for: `m` (mainnet) or `t` (testnet). It is part of the
  signed message, so the request is only valid there.
  """
  signer: str
  """Base58 address of the signing key: the account withdrawn from (withdrawals are signed by
  the master key only).
  """
  ts: int
  """Request time signed into the request, epoch ms. The venue refuses it once more than 60 s
  from its clock, so send within that window.
  """
  signature: str
  """Base58 Ed25519 signature: unique to this request, and the value the venue deduplicates
  on.
  """
  body: str
  """The exact JSON body posted to `/exchange` (RFC 8785 canonical `{a, n, u, ts, s, v}`),
  sent unchanged.
  """

  @property
  def action(self) -> dict[str, Any]:
    """The signed action (`a`): `type`, `destination`, `amount`, and `asset`/`time` when set."""
    return json.loads(self.body)['a']
