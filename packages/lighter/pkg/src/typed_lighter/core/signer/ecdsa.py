"""ECDSA API keys: secp256k1, as lighter-go's `signer.ECDSAKeyManager` signs with them.

- A private key is a 32-byte big-endian scalar in [1, n); its public key, the one a slot
  registers, is the 33-byte compressed SEC1 point (`02`/`03` || x).
- `sign` is EIP-191 `personal_sign`: keccak256(`"\\x19Ethereum Signed Message:\\n"` + the
  message's decimal length + the message), signed with an RFC 6979 deterministic nonce and a
  low s, sent as 64 bytes r || s (no recovery id). A transaction signs its 40-byte hash, so
  the prefix ends in `40`; an auth token signs its ASCII `{deadline}:{account}:{key}`.
- `verify` is go-ethereum's `crypto.VerifySignature`: exactly 64 bytes, r and s in [1, n),
  and s in the lower half.
- `address` is what `GET /apikeys` reports for an ECDSA key instead of its public key.

Key derivation and signing go through `eth-keys` (with `coincurve`, installed with the
package on Python < 3.14, as its constant-time backend), imported on first use as `l1` imports `eth-account`. Point
decompression and verification are pure Python: they only ever see public data.
"""

from typing_extensions import TYPE_CHECKING

from ..exc import AuthError

if TYPE_CHECKING:
  from eth_keys.datatypes import PrivateKey

P = 2**256 - 2**32 - 977
"""The secp256k1 field prime."""
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
"""The secp256k1 group order."""
G = (
  0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
  0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8,
)
"""The secp256k1 generator."""
PRIVATE_KEY_LENGTH = 32
PUBLIC_KEY_LENGTH = 33
SIGNATURE_LENGTH = 64
ZERO_PUBLIC_KEY = b'\x02' + bytes(32)
"""The revoke key: registering it empties a slot. It is not a curve point."""
ADDRESS_DOMAIN = b'LIGHTER_L2_ECDSA_V1'
"""Domain tag of an ECDSA key's address, so it differs from the key's Ethereum address."""

Point = tuple[int, int]
"""An affine point."""
Jacobian = tuple[int, int, int]
"""A point in Jacobian coordinates; z = 0 is the point at infinity."""


def check_private_key(raw: bytes) -> bytes:
  """`raw`, checked to be a valid 32-byte private key (go-ethereum `crypto.ToECDSA`).

  Raises:
    AuthError: Not 32 bytes, zero, or not below n (Go's messages).
  """
  if len(raw) != PRIVATE_KEY_LENGTH:
    raise AuthError('invalid ecdsa private key: invalid length, need 256 bits')
  value = int.from_bytes(raw, 'big')
  if value >= N:
    raise AuthError('invalid ecdsa private key: invalid private key, >=N')
  if value == 0:
    raise AuthError('invalid ecdsa private key: invalid private key, zero or negative')
  return raw


def load_private_key(private_key: bytes) -> 'PrivateKey':
  """The `eth-keys` key object of a valid 32-byte private key (it derives the public key)."""
  from eth_keys.datatypes import PrivateKey

  return PrivateKey(private_key)


def public_key(private_key: bytes) -> bytes:
  """The 33-byte compressed public key of a valid 32-byte private key."""
  return load_private_key(private_key).public_key.to_compressed_bytes()


def keccak256(*parts: bytes) -> bytes:
  """Keccak-256 of the concatenated parts."""
  from eth_utils.crypto import keccak

  return keccak(b''.join(parts))


def signing_hash(message: bytes) -> bytes:
  """The EIP-191 `personal_sign` digest of `message` (go-ethereum `accounts.TextHash`)."""
  return keccak256(b'\x19Ethereum Signed Message:\n%d' % len(message), message)


def sign(message: bytes, private_key: 'bytes | PrivateKey') -> bytes:
  """`personal_sign` of `message`: 64 bytes r || s, low s, deterministic nonce.

  Args:
    message: The bytes to sign: a 40-byte transaction hash, or an auth token's message.
    private_key: A valid 32-byte private key, or its `load_private_key` object (which
      skips deriving the public key again).
  """
  key = load_private_key(private_key) if isinstance(private_key, bytes) else private_key
  signature = key.sign_msg_hash(signing_hash(message))
  return signature.r.to_bytes(32, 'big') + signature.s.to_bytes(32, 'big')


def normalize_signature(sig: bytes) -> bytes:
  """A 64-byte r || s signature with s moved to the lower half (s -> n - s), which Lighter
  requires. Both forms verify under the same key, and no recovery id is sent, so the swap
  needs nothing else. Signers such as cloud KMS secp256k1 keys may return a high s."""
  s = int.from_bytes(sig[32:], 'big')
  if s <= N // 2:
    return sig
  return sig[:32] + (N - s).to_bytes(32, 'big')


def decompress(pk: bytes) -> Point | None:
  """The point of a 33-byte compressed public key, or `None` if it is not one.

  The prefix must be `02` or `03` and x canonical (< p), as libsecp256k1 requires.
  """
  if len(pk) != PUBLIC_KEY_LENGTH or pk[0] not in (2, 3):
    return None
  x = int.from_bytes(pk[1:], 'big')
  if x >= P:
    return None
  rhs = (pow(x, 3, P) + 7) % P
  y = pow(rhs, (P + 1) // 4, P)
  if y * y % P != rhs:
    return None
  if y & 1 != pk[0] & 1:
    y = P - y
  return x, y


def is_valid_public_key(pk: bytes) -> bool:
  """Go `IsValidECDSAPubKey`: a compressed curve point, or the zero (revoke) key."""
  return pk == ZERO_PUBLIC_KEY or decompress(pk) is not None


def uncompressed(pk: bytes) -> bytes:
  """x || y (64 bytes) of a valid compressed public key.

  Raises:
    ValueError: `pk` is not a compressed curve point.
  """
  point = decompress(pk)
  if point is None:
    raise ValueError('not a compressed secp256k1 public key')
  return point[0].to_bytes(32, 'big') + point[1].to_bytes(32, 'big')


def address(pk: bytes) -> str:
  """The EIP-55 `0x` address `GET /apikeys` reports for an ECDSA key: the last 20 bytes of
  keccak256(`LIGHTER_L2_ECDSA_V1` || x || y).

  Raises:
    ValueError: `pk` is not a compressed curve point.
  """
  from eth_utils.address import to_checksum_address

  return to_checksum_address(keccak256(ADDRESS_DOMAIN, uncompressed(pk))[12:])


# ---------------------------------------------------------------- verification


def double(p: Jacobian) -> Jacobian:
  """2 * p (a = 0)."""
  x, y, z = p
  if z == 0 or y == 0:
    return 0, 1, 0
  ysq = y * y % P
  s = 4 * x * ysq % P
  m = 3 * x * x % P
  nx = (m * m - 2 * s) % P
  ny = (m * (s - nx) - 8 * ysq * ysq) % P
  return nx, ny, 2 * y * z % P


def add(p: Jacobian, q: Jacobian) -> Jacobian:
  """p + q."""
  if p[2] == 0:
    return q
  if q[2] == 0:
    return p
  x1, y1, z1 = p
  x2, y2, z2 = q
  z1sq, z2sq = z1 * z1 % P, z2 * z2 % P
  u1, u2 = x1 * z2sq % P, x2 * z1sq % P
  s1, s2 = y1 * z2sq * z2 % P, y2 * z1sq * z1 % P
  if u1 == u2:
    return double(p) if s1 == s2 else (0, 1, 0)
  h, r = (u2 - u1) % P, (s2 - s1) % P
  hsq = h * h % P
  hcu = hsq * h % P
  nx = (r * r - hcu - 2 * u1 * hsq) % P
  ny = (r * (u1 * hsq - nx) - s1 * hcu) % P
  return nx, ny, h * z1 * z2 % P


def mul_add(a: int, p: Point, b: int, q: Point) -> Jacobian:
  """a * p + b * q (Shamir's trick)."""
  jp, jq = (*p, 1), (*q, 1)
  both = add(jp, jq)
  acc: Jacobian = (0, 1, 0)
  for i in range(max(a.bit_length(), b.bit_length()) - 1, -1, -1):
    acc = double(acc)
    bits = (a >> i & 1, b >> i & 1)
    if bits == (1, 1):
      acc = add(acc, both)
    elif bits == (1, 0):
      acc = add(acc, jp)
    elif bits == (0, 1):
      acc = add(acc, jq)
  return acc


def verify(*, pk: bytes, message: bytes, sig: bytes) -> bool:
  """go-ethereum `crypto.VerifySignature(pk, accounts.TextHash(message), sig)`.

  Args:
    pk: The 33-byte compressed public key.
    message: The signed bytes (before the EIP-191 hashing).
    sig: The 64-byte r || s signature; a 65-byte one (with v) is rejected, as in Go.
  """
  if len(sig) != SIGNATURE_LENGTH:
    return False
  point = decompress(pk)
  if point is None:
    return False
  r = int.from_bytes(sig[:32], 'big')
  s = int.from_bytes(sig[32:], 'big')
  if not (0 < r < N and 0 < s <= N // 2):
    return False
  z = int.from_bytes(signing_hash(message), 'big') % N
  w = pow(s, -1, N)
  x, _, zr = mul_add(z * w % N, G, r * w % N, point)
  if zr == 0:
    return False
  return x * pow(zr * zr % P, -1, P) % P % N == r
