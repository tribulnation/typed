"""The pre-signed EVM withdrawal: built and signed once, persisted, sent later."""

from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class SignedWithdrawal:
  """An EVM withdrawal signed by the main wallet, not yet sent.

  Holds only JSON-plain values, so `SignedWithdrawal(**json.loads(json.dumps(asdict(s))))`
  rebuilds it exactly, and no secret: the agent's per-request signature (`user`,
  `signer`, `nonce`, `signature`) is added when it is sent.

  The main wallet's signature stays usable for about an hour: Aster accepts a
  `userNonce` up to one hour away from the request `nonce`, which is drawn at send time.
  Sending the same withdrawal twice is not documented to be refused; reconcile before
  resending.
  """

  url: str
  """The full URL it is sent to. `send_signed` refuses it on another surface or
  network."""
  user: str
  """The account (main wallet) address that signed it."""
  query: str
  """The exact query string sent: the withdrawal parameters, then `userNonce` and
  `userSignature`, URL-encoded."""
  user_nonce: int
  """`userNonce`, epoch microseconds at signing. Signed into the withdraw `Action`, so
  it identifies this withdrawal before it is sent."""
  user_signature: str
  """`userSignature`: the main wallet's EIP-712 signature of the withdraw `Action`."""
  digest: str
  """The EIP-712 digest of the withdraw `Action` (`0x` hex), which `user_signature`
  signs. Aster's reply carries a `hash` documented as the digest of the user signature;
  that it equals this value is not verified."""
