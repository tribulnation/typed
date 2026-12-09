"""Standard auth tokens: `{deadline}:{account_index}:{api_key_index}:{signature_hex}`.

lighter-go `types.ConstructAuthToken`: the message is the first three segments. What is
signed depends on the key type:

- ECgFp5: the message's UTF-8 bytes are read as 8-byte little-endian field elements (the
  last one zero-padded), hashed with Poseidon2 to a GF(p^5) element, and Schnorr-signed
  (80 bytes).
- ECDSA: the message's bytes themselves, with `personal_sign` (so the EIP-191 prefix carries
  the message's own length, not 40), as 64 bytes r || s.

The signature is appended as lowercase hex, without `0x`. The venue's docs call that last
segment "random hex"; it is the signature.
"""

from datetime import datetime

from ..exc import BadRequest
from ..types import timestamp_seconds
from . import field
from .key import check_signature, key_type, verify_signature
from .poseidon2 import bytes_to_elements, hash_to_fp5
from .txs.base import MessageSigner


def auth_message_hash(message: str) -> bytes:
  """The 40-byte hash an ECgFp5 key's auth token signature covers."""
  return field.to_bytes(hash_to_fp5(bytes_to_elements(message.encode())))


def auth_signed_bytes(message: str, *, ecdsa: bool) -> bytes:
  """What an auth token's signature covers: the message itself for an ECDSA key, its
  Poseidon2 hash for an ECgFp5 key."""
  return message.encode() if ecdsa else auth_message_hash(message)


def aware(value: datetime, name: str) -> datetime:
  """`value`, checked to be timezone-aware.

  A signed time is committed to by the signature, so a naive `datetime` (which Python would
  read as local time) is refused rather than guessed at.

  Raises:
    BadRequest: `value` is naive.
  """
  if value.tzinfo is None or value.utcoffset() is None:
    raise BadRequest(
      f'{name} must be a timezone-aware datetime, e.g. datetime.now(timezone.utc); '
      f'got the naive {value.isoformat()}'
    )
  return value


def auth_token(
  signer: MessageSigner, *, deadline: datetime, account_index: int, api_key_index: int
) -> str:
  """Build a standard auth token.

  Args:
    signer: The API key of `api_key_index`, of either type.
    deadline: Expiry, sent in whole epoch seconds. Lighter rejects a token whose expiry is
      more than 8 hours ahead at the time of the request.
    account_index: Account the token authenticates.
    api_key_index: Slot of the signing key.

  Raises:
    BadRequest: `deadline` is naive.
  """
  deadline = aware(deadline, 'deadline')
  return sign_auth_message(
    signer, f'{timestamp_seconds.dump(deadline)}:{account_index}:{api_key_index}'
  )


def sign_auth_message(signer: MessageSigner, message: str) -> str:
  """Append the signature of an auth token's `{deadline}:{account_index}:{api_key_index}`
  message to it, with no check on the values it holds.

  Args:
    signer: The API key named in `message`, of either type (read off its `public_key`).
    message: The token's first three segments.

  Raises:
    LogicError: The signer returned a signature of the wrong length for its scheme.
  """
  scheme = key_type(signer)
  signed = auth_signed_bytes(message, ecdsa=scheme == 'ecdsa')
  return f'{message}:{check_signature(scheme, signer.sign(signed)).hex()}'


def verify_auth_token(token: str, public_key: bytes) -> bool:
  """Whether a standard auth token's signature is valid for `public_key`.

  Args:
    token: The token.
    public_key: A 40-byte ECgFp5 or 33-byte ECDSA public key.
  """
  message, _, signature = token.rpartition(':')
  try:
    sig = bytes.fromhex(signature)
  except ValueError:
    return False
  ecdsa = len(public_key) == 33
  return verify_signature(public_key, auth_signed_bytes(message, ecdsa=ecdsa), sig)
