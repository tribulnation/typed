"""Pacifica's two signature schemes, one per account family.

Both sign the same text: the request as compact JSON with its keys sorted at every level.
Solana keys sign its bytes with Ed25519; EVM keys sign it inside EIP-712 typed data,
together with the account it acts for.
"""

from typing_extensions import Literal, Protocol, TypedDict
from dataclasses import dataclass, field

import base58
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from eth_account import Account
from eth_account.signers.local import LocalAccount

from .exc import AuthError

DOMAIN = {'name': 'Pacifica', 'version': '1'}
"""EIP-712 domain. It has no `chainId`: the same on every network."""
TYPES = {
  'PacificaAuthorization': [
    {'name': 'subject', 'type': 'string'},
    {'name': 'message', 'type': 'string'},
  ]
}
"""EIP-712 type of every signed request."""


class Eip712Signature(TypedDict):
  """An EVM signature as Pacifica takes it."""

  type: Literal['eip712']
  value: str
  """`0x`-prefixed 65-byte signature."""


Signature = str | Eip712Signature
"""A signature on the wire: base58 text for Solana keys, an object for EVM keys."""


class Signer(Protocol):
  """A private key that signs requests."""

  @property
  def address(self) -> str:
    """The key's own address."""
    ...

  def sign(self, message: str, *, subject: str) -> Signature:
    """Sign `message` on behalf of the account `subject`."""
    ...


@dataclass(frozen=True)
class SolanaSigner:
  """An Ed25519 key of a Solana account or agent wallet."""

  key: Ed25519PrivateKey = field(repr=False)
  address: str

  def sign(self, message: str, *, subject: str) -> str:
    """Sign the message's bytes; `subject` is not part of a Solana signature."""
    return base58.b58encode(self.key.sign(message.encode())).decode()


@dataclass(frozen=True)
class EvmSigner:
  """A secp256k1 key of an EVM account or agent wallet."""

  key: LocalAccount = field(repr=False)

  @property
  def address(self) -> str:
    """The key's address, in lowercase as Pacifica reports it."""
    return self.key.address.lower()

  def sign(self, message: str, *, subject: str) -> Eip712Signature:
    """Sign `PacificaAuthorization{subject, message}`."""
    signed = self.key.sign_typed_data(
      DOMAIN, TYPES, {'subject': subject, 'message': message}
    )
    return {'type': 'eip712', 'value': '0x' + bytes(signed.signature).hex()}


def parse_key(private_key: str) -> Signer:
  """Read a private key: `0x` hex for an EVM key, otherwise the base58 text a Solana
  wallet exports (64 bytes: the secret seed, then the public key).

  Raises:
    AuthError: The key is neither.
  """
  if private_key.startswith('0x'):
    try:
      return EvmSigner(Account.from_key(private_key))
    except Exception:
      raise AuthError('Invalid EVM private key') from None
  else:
    try:
      raw = base58.b58decode(private_key)
      key = Ed25519PrivateKey.from_private_bytes(raw[:32])
    except ValueError:
      raise AuthError('Invalid Solana private key') from None
    if raw[32:] != key.public_key().public_bytes_raw():
      raise AuthError('Invalid Solana private key: expected its 64-byte base58 export')
    return SolanaSigner(key, address=base58.b58encode(raw[32:]).decode())
