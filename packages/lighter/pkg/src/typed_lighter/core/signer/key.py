"""API keys: the `Signer` protocol every signing path goes through, `PythonSigner` (ECgFp5) and
`EcdsaSigner` (secp256k1).

A `Signer` is one Lighter API key. Its whole job is lighter-go's own `signer.Signer`
interface: sign a message. Everything else (validation, hashing, `tx_info` encoding, auth
tokens) is shared Python code on top of it, so another backend (a compiled one, an HSM, a
remote signing service) only has to implement `public_key` and `sign`, and every
transaction type works with it unchanged.

Lighter has two key types, told apart by length, as lighter-go and the official Python SDK
do:

- ECDSA (secp256k1): a 32-byte private key and a 33-byte compressed public key. New keys
  default to it; see `ecdsa`.
- ECgFp5 (Schnorr over ECgFp5 with Poseidon2): a 40-byte private key and a 40-byte public
  key. Lighter is deprecating these after a transition period; see `schnorr`.

A signer's scheme is read off its public key's length, so a `Signer` written before ECDSA
keys existed (40-byte public key, Schnorr `sign`) keeps working unchanged.
"""

from typing_extensions import TYPE_CHECKING, Literal, Protocol
from dataclasses import dataclass, field
import secrets

from ..exc import AuthError, LogicError
from . import ecdsa, schnorr
from .curve import N

if TYPE_CHECKING:
  from eth_keys.datatypes import PrivateKey

KeyType = Literal['ecgfp5', 'ecdsa']
"""An API key's signature scheme: `'ecgfp5'` (Schnorr, 40-byte keys) or `'ecdsa'` (secp256k1,
32-byte private and 33-byte public keys). `GET /apikeys` reports them as `key_type` 0 and 1."""


class Signer(Protocol):
  """One API key: signs what Lighter's signature covers, in the key's own scheme.

  - ECgFp5 key: `public_key` is 40 bytes, and `sign` takes a 40-byte Poseidon2 hash and
    returns the 80-byte Schnorr signature (s || e, little-endian).
  - ECDSA key: `public_key` is the 33-byte compressed secp256k1 point, and `sign` takes the
    signed bytes (a 40-byte transaction hash, or an auth token's ASCII message) and returns
    the 64-byte r || s of their EIP-191 `personal_sign` (low s, no recovery id).
  """

  @property
  def public_key(self) -> bytes:
    """The public key registered on the venue for this key's slot (40 or 33 bytes)."""
    ...

  def sign(self, msg_hash: bytes) -> bytes:
    """The signature of a 40-byte transaction hash (or, for an ECDSA key, of an auth token's message)."""
    ...


def public_key_type(public_key: bytes) -> KeyType:
  """The scheme of a public key, from its length (40 ECgFp5, 33 ECDSA).

  Raises:
    LogicError: The length is neither.
  """
  if len(public_key) == schnorr.PUBLIC_KEY_LENGTH:
    return 'ecgfp5'
  if len(public_key) == ecdsa.PUBLIC_KEY_LENGTH:
    return 'ecdsa'
  raise LogicError(
    f'A Signer public key is 40 bytes (ECgFp5) or 33 bytes (ECDSA), got {len(public_key)}'
  )


def key_type(signer: object) -> KeyType:
  """The scheme a signer signs in, read off its `public_key`.

  Anything without a `public_key` (a bare message signer) is taken for ECgFp5, the only
  scheme there was before ECDSA keys.

  Raises:
    LogicError: The public key is neither 40 nor 33 bytes long.
  """
  pk = getattr(signer, 'public_key', None)
  return 'ecgfp5' if pk is None else public_key_type(pk)


SIGNATURE_LENGTHS: dict[KeyType, int] = {
  'ecgfp5': schnorr.SIGNATURE_LENGTH,
  'ecdsa': ecdsa.SIGNATURE_LENGTH,
}
"""Signature length per scheme: 80 bytes (ECgFp5 s || e), 64 bytes (ECDSA r || s)."""


def check_signature(scheme: KeyType, sig: bytes) -> bytes:
  """A signer's output, checked against its scheme's format before it goes on the wire.

  An ECDSA signature with a high s (as some KMS/HSM backends return) is moved to the lower
  half, which Lighter requires and which keeps it valid (see `ecdsa.normalize_signature`).

  Raises:
    LogicError: The signature has the wrong length for its scheme (a 65-byte r || s || v, a
      DER encoding, ...).
  """
  sig = bytes(sig)
  expected = SIGNATURE_LENGTHS[scheme]
  if len(sig) != expected:
    form = '64 bytes r || s, no recovery id' if scheme == 'ecdsa' else '80 bytes s || e'
    raise LogicError(
      f'A {scheme} Signer must return a {expected}-byte signature ({form}), got {len(sig)}'
    )
  return ecdsa.normalize_signature(sig) if scheme == 'ecdsa' else sig


def verify_signature(public_key: bytes, message: bytes, sig: bytes) -> bool:
  """Whether `sig` is a valid signature of `message` under `public_key`, in its scheme.

  Args:
    public_key: A 40-byte ECgFp5 or 33-byte ECDSA public key.
    message: What was signed (`Signer.sign`'s argument).
    sig: The signature.
  """
  if len(public_key) == ecdsa.PUBLIC_KEY_LENGTH:
    return ecdsa.verify(pk=public_key, message=message, sig=sig)
  return schnorr.verify(pk=public_key, msg_hash=message, sig=sig)


@dataclass(frozen=True, kw_only=True)
class ApiKeyPair:
  """A freshly generated API key pair, hex-encoded as lighter-go prints it."""

  private_key: str = field(repr=False)
  """Private key, `0x`-prefixed: 32 bytes for ECDSA, 40 for ECgFp5. Register its public half
  with `change_api_key` before use."""
  public_key: str
  """Public key: for ECDSA, the 33-byte compressed key `0x`-prefixed; for ECgFp5, the 40
  bytes as bare lowercase hex. Only an ECgFp5 key is listed by `GET /apikeys` in this form:
  to find a key there, compare with `listed_public_key`."""

  @property
  def key_type(self) -> KeyType:
    """The pair's scheme."""
    return public_key_type(bytes.fromhex(self.public_key.removeprefix('0x')))

  @property
  def listed_public_key(self) -> str:
    """What `GET /apikeys` (`client.api.account.keys.list`) reports as this key's
    `public_key`: for ECgFp5 the public key itself; for ECDSA its EIP-55 `0x` address (see
    `ecdsa.address`). Compare case-insensitively, as an address's checksum casing is not
    part of its value."""
    if self.key_type == 'ecdsa':
      return ecdsa.address(bytes.fromhex(self.public_key.removeprefix('0x')))
    return self.public_key


def decode_hex_key(private_key: str) -> bytes:
  """The bytes of a hex private key, `0x` optional.

  Raises:
    AuthError: The key is not hex.
  """
  try:
    return bytes.fromhex(private_key.removeprefix('0x'))
  except ValueError:
    raise AuthError('invalid private key: not hex') from None


def parse_private_key(private_key: str) -> int:
  """The private scalar of a hex ECgFp5 private key (40 bytes little-endian, optional `0x`).

  Like Go's `NewKeyManager`, a value >= n is reduced mod n.

  Raises:
    AuthError: The key is not hex, or not 40 bytes long.
  """
  raw = decode_hex_key(private_key)
  if len(raw) != schnorr.PRIVATE_KEY_LENGTH:
    raise AuthError(f'invalid private key length. expected: 40 got: {len(raw)}')
  return schnorr.scalar_from_bytes(raw)


@dataclass(frozen=True)
class PythonSigner:
  """`Signer` for an ECgFp5 key, in pure Python.

  Deterministic apart from the hedged nonce (see `schnorr`); no global state, so any number
  of keys, accounts and networks can sign concurrently in one process. Not constant-time
  (see `typed_lighter.core.signer`).

  Examples:
    ```python
    key = PythonSigner.from_hex('0x...')
    signature = key.sign(msg_hash)
    ```
  """

  scalar: int = field(repr=False)
  """The private scalar, in [0, n)."""
  public_key: bytes
  """The 40-byte public key: build with `from_scalar`, `from_hex` or `generate`, which derive it."""

  @classmethod
  def from_scalar(cls, scalar: int) -> 'PythonSigner':
    """Wrap a private scalar (reduced mod n), deriving its public key.

    Args:
      scalar: The private scalar.
    """
    scalar %= N
    return cls(scalar=scalar, public_key=schnorr.public_key(scalar))

  @classmethod
  def from_hex(cls, private_key: str) -> 'PythonSigner':
    """Load a hex ECgFp5 private key, as `GenerateSchnorrAPIKey` prints it.

    Args:
      private_key: 40 bytes of hex, `0x` optional.

    Raises:
      AuthError: The key is not 40 bytes of hex.
    """
    return cls.from_scalar(parse_private_key(private_key))

  @classmethod
  def generate(cls) -> 'PythonSigner':
    """A fresh key, uniform in [0, n) from the OS CSPRNG (Go uses `crypto/rand` the same way)."""
    return cls.from_scalar(secrets.randbelow(N))

  @property
  def key_type(self) -> KeyType:
    """Always `'ecgfp5'`."""
    return 'ecgfp5'

  def sign(self, msg_hash: bytes) -> bytes:
    """Sign a 40-byte message hash with a hedged nonce.

    Args:
      msg_hash: The 40-byte Poseidon2 hash to sign.
    """
    return schnorr.sign(msg_hash, self.scalar)

  def key_pair(self) -> ApiKeyPair:
    """This key, hex-encoded: the private key `0x`-prefixed, the public key bare, as the venue reports it."""
    return ApiKeyPair(
      private_key='0x' + schnorr.scalar_to_bytes(self.scalar).hex(),
      public_key=self.public_key.hex(),
    )


@dataclass(frozen=True)
class EcdsaSigner:
  """`Signer` for an ECDSA (secp256k1) key, through `eth-keys`.

  Signatures are deterministic (RFC 6979) and low-s, byte for byte what lighter-go's
  `ECDSAKeyManager` produces. Signing is constant-time only with `eth-keys`' `coincurve`
  backend, which the package installs on Python < 3.14; without it (Python 3.14+, unless
  you `pip install coincurve`) `eth-keys` falls back to pure Python, which is not, and is
  about 20 times slower.

  Examples:
    ```python
    key = EcdsaSigner.from_hex('0x...')
    signature = key.sign(tx_hash)
    ```
  """

  private_key: bytes = field(repr=False)
  """The 32-byte big-endian private key, in [1, n)."""
  public_key: bytes
  """The 33-byte compressed public key: build with `from_bytes`, `from_hex` or `generate`, which derive it."""
  key: 'PrivateKey' = field(init=False, repr=False, compare=False)
  """The `eth-keys` key object `sign` uses, loaded once."""

  def __post_init__(self):
    """Check the key's range and that `public_key` is its own.

    Raises:
      AuthError: The private key is not 32 bytes in [1, n), or `public_key` is not its
        public key (it would sign with one key and name another).
    """
    raw = ecdsa.check_private_key(bytes(self.private_key))
    key = ecdsa.load_private_key(raw)
    if bytes(self.public_key) != key.public_key.to_compressed_bytes():
      raise AuthError('EcdsaSigner: public_key is not the public key of private_key')
    object.__setattr__(self, 'private_key', raw)
    object.__setattr__(self, 'key', key)

  @classmethod
  def from_bytes(cls, private_key: bytes) -> 'EcdsaSigner':
    """Wrap a 32-byte private key, deriving its public key.

    Args:
      private_key: The key, big-endian.

    Raises:
      AuthError: Not 32 bytes, zero, or not below the curve order (go-ethereum's messages).
    """
    raw = ecdsa.check_private_key(bytes(private_key))
    return cls(private_key=raw, public_key=ecdsa.public_key(raw))

  @classmethod
  def from_hex(cls, private_key: str) -> 'EcdsaSigner':
    """Load a hex ECDSA private key, as `GenerateAPIKey`/`create_api_key` print it.

    Args:
      private_key: 32 bytes of hex, `0x` optional.

    Raises:
      AuthError: The key is not 32 bytes of hex, or out of range.
    """
    return cls.from_bytes(decode_hex_key(private_key))

  @classmethod
  def generate(cls) -> 'EcdsaSigner':
    """A fresh key, uniform in [1, n) from the OS CSPRNG."""
    return cls.from_bytes((1 + secrets.randbelow(ecdsa.N - 1)).to_bytes(32, 'big'))

  @property
  def key_type(self) -> KeyType:
    """Always `'ecdsa'`."""
    return 'ecdsa'

  @property
  def address(self) -> str:
    """The EIP-55 `0x` address `GET /apikeys` reports for this key instead of its public key."""
    return ecdsa.address(self.public_key)

  def sign(self, msg_hash: bytes) -> bytes:
    """The 64-byte r || s `personal_sign` signature of `msg_hash`.

    Args:
      msg_hash: The signed bytes: a 40-byte transaction hash, or an auth token's message.
    """
    return ecdsa.sign(msg_hash, self.key)

  def key_pair(self) -> ApiKeyPair:
    """This key, hex-encoded as lighter-go prints it: both halves `0x`-prefixed."""
    return ApiKeyPair(
      private_key='0x' + self.private_key.hex(), public_key='0x' + self.public_key.hex()
    )


def signer_from_hex(private_key: str) -> PythonSigner | EcdsaSigner:
  """Load a hex API private key of either type, told apart by length as lighter-go does.

  Args:
    private_key: 32 bytes of hex (ECDSA) or 40 bytes (ECgFp5), `0x` optional.

  Raises:
    AuthError: The key is not hex, is neither 32 nor 40 bytes long, or (ECDSA) is out of
      range.
  """
  raw = decode_hex_key(private_key)
  if len(raw) == ecdsa.PRIVATE_KEY_LENGTH:
    return EcdsaSigner.from_bytes(raw)
  if len(raw) == schnorr.PRIVATE_KEY_LENGTH:
    return PythonSigner.from_scalar(schnorr.scalar_from_bytes(raw))
  raise AuthError(  # lighter-go `NewTxClient`'s own message, word for word
    'invalid private key length: expected 32 (ECDSA) or 40 (Schnorr) bytes, '
    f'got {len(raw)}'
  )


def generate_api_key(key_type: KeyType = 'ecdsa') -> ApiKeyPair:
  """Generate a fresh API key pair locally (lighter-go `GenerateAPIKey`, or
  `GenerateSchnorrAPIKey` for `'ecgfp5'`).

  Args:
    key_type: The key's scheme. ECDSA, as upstream defaults to; ECgFp5 only for a
      deployment that does not take ECDSA keys (Lighter on Robinhood Chain).
  """
  if key_type == 'ecgfp5':
    return PythonSigner.generate().key_pair()
  return EcdsaSigner.generate().key_pair()
