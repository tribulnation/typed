"""Credentials and request signing, shared by the HTTP and WebSocket transports."""

from typing_extensions import Iterable, Self
from dataclasses import dataclass, field
import base64
import binascii
import os

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from typed_core.exceptions import AuthError

from .types import timestamp_millis

WINDOW = '5000'
"""Milliseconds a signature stays valid: Backpack's default."""


@dataclass(frozen=True, kw_only=True)
class Signature:
  """A signature and the timestamp it covers."""

  value: str = field(repr=False)
  timestamp: str


@dataclass(frozen=True, kw_only=True)
class Credentials:
  """A Backpack API key: an Ed25519 key pair."""

  api_key: str
  """The public key in base64, as Backpack shows it."""
  private_key: Ed25519PrivateKey = field(repr=False)

  @classmethod
  def from_secret(cls, api_secret: str) -> Self:
    """Build the key pair from the API secret, which determines the API key.

    Raises:
      AuthError: The secret is not a base64 Ed25519 private key.
    """
    try:
      private_key = Ed25519PrivateKey.from_private_bytes(
        base64.b64decode(api_secret, validate=True)
      )
    except (binascii.Error, ValueError):
      raise AuthError(
        'Invalid API secret: expected a base64 Ed25519 private key.'
      ) from None
    public_key = private_key.public_key().public_bytes_raw()
    return cls(api_key=base64.b64encode(public_key).decode(), private_key=private_key)

  def sign(self, commands: Iterable[str]) -> Signature:
    """Sign one request at the current time.

    Args:
      commands: What the request does, each as `command` builds it. Only a batch of orders
        has more than one.
    """
    timestamp = str(timestamp_millis.now())
    message = '&'.join([*commands, f'timestamp={timestamp}', f'window={WINDOW}'])
    value = base64.b64encode(self.private_key.sign(message.encode())).decode()
    return Signature(value=value, timestamp=timestamp)


def resolve_credentials(api_secret: str | None) -> Credentials:
  """Build the credentials from `api_secret`, or else from `BACKPACK_API_SECRET`.

  Raises:
    AuthError: The secret is missing or malformed.
  """
  api_secret = api_secret or os.environ.get('BACKPACK_API_SECRET')
  if not api_secret:
    raise AuthError(
      'Missing credentials: set BACKPACK_API_SECRET, pass api_secret, or use '
      '`public=True` for public data only.'
    )
  return Credentials.from_secret(api_secret)


def command(instruction: str, params: Iterable[tuple[str, str]] = ()) -> str:
  """Describe one command as Backpack signs it.

  Args:
    instruction: Backpack's name for the operation, such as `orderExecute`.
    params: Names and values as sent. They are signed in the order of their names, and the
      values of a repeated one in the order given.
  """
  ordered = sorted(params, key=lambda param: param[0])
  return '&'.join(
    f'{name}={value}' for name, value in [('instruction', instruction), *ordered]
  )
