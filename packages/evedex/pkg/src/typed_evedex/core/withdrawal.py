"""Sign-only withdrawals: the signed `POST /api/transfer/pf/withdraw` body, held to send later.

The EIP-712 `withdraw` struct covers only `recipient` and `amount` (no nonce, no expiry),
so a signature never expires and two withdrawals of the same amount to the same recipient
carry the same signature. The venue answers a withdrawal with its own transfer `id`; nothing
signed identifies one before it is sent.
"""

from typing_extensions import Any, Mapping
from dataclasses import dataclass
from decimal import Decimal

from eth_account import Account
from eth_account.messages import encode_typed_data
from eth_utils.crypto import keccak

from .exc import LogicError
from .signing import SCALE, typed_data
from .wire import dumps

WITHDRAW_PATH = '/api/transfer/pf/withdraw'
"""The withdrawal endpoint, always `POST`."""


@dataclass(frozen=True, kw_only=True)
class SignedWithdrawal:
  """A withdrawal signed by the wallet and not yet sent.

  Every field is plain JSON, so `SignedWithdrawal(**json.loads(json.dumps(asdict(w))))`
  rebuilds it exactly. It holds no credential: the session or API key is added when it is
  sent. The signature does not expire and has no nonce, so sending the same object twice
  makes two withdrawals.
  """

  body: str
  """The exact JSON body the venue receives, signature included."""
  recipient: str
  """Recipient wallet address, as signed."""
  amount: str
  """Amount, rounded down to 8 places, as sent and signed."""
  signature: str
  """The EIP-712 `withdraw` signature. Deterministic: the same wallet, recipient, amount
  and chain always give the same one."""
  digest: str
  """`0x`-hex EIP-712 hash of the signed struct; the same determinism applies."""
  address: str
  """The wallet that signed, recovered from the signature."""
  chain_id: int
  """Chain id of the signing domain, which tells the environment apart."""


def signed_withdrawal(body: Mapping[str, Any], *, chain_id: int) -> SignedWithdrawal:
  """Wrap a signed withdrawal body (`signing.sign_action(..., 'withdraw', ...)`).

  Args:
    body: The signed body, with `recipient`, `amount` and `signature`.
    chain_id: The chain id it was signed for.

  Raises:
    LogicError: The body lacks a signed member.
  """
  try:
    recipient, amount, signature = body['recipient'], body['amount'], body['signature']
  except KeyError as e:
    raise LogicError(f'Signed withdrawal body lacks {e.args[0]!r}') from None
  message = {'recipient': recipient, 'amount': int(Decimal(amount) * SCALE)}
  signable = encode_typed_data(
    full_message=typed_data('withdraw', message, chain_id=chain_id)
  )
  digest = keccak(b'\x19' + signable.version + signable.header + signable.body)
  return SignedWithdrawal(
    body=dumps(body),
    recipient=recipient,
    amount=amount,
    signature=signature,
    digest='0x' + digest.hex(),
    address=Account.recover_message(signable, signature=signature),
    chain_id=chain_id,
  )
