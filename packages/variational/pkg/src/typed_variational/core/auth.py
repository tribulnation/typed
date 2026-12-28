"""The API key, and the headers that sign a request with it."""

from dataclasses import dataclass, field
import hashlib

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from .exc import AuthError


@dataclass(frozen=True, kw_only=True)
class Credentials:
  """An API key and the environment it belongs to."""

  key: Ed25519PrivateKey = field(repr=False)
  """The private half of the API key."""
  environment: str
  """Environment name, part of every signature."""

  @classmethod
  def parse(cls, private_key: str, *, environment: str) -> 'Credentials':
    """Read a private key as Variational's app shows it.

    Args:
      private_key: The 32-byte private key in hex, with or without `0x`.
      environment: Name of the environment the key was created in.

    Raises:
      AuthError: It is not 32 bytes of hex.
    """
    try:
      key = Ed25519PrivateKey.from_private_bytes(
        bytes.fromhex(private_key.removeprefix('0x'))
      )
    except ValueError:
      raise AuthError('The private key is not 32 bytes of hex') from None
    return cls(key=key, environment=environment)

  @property
  def public_key(self) -> str:
    """The public half, which identifies the API key: `0x` and 64 hex characters."""
    return f'0x{self.key.public_key().public_bytes_raw().hex()}'

  def headers(
    self, *, method: str, target: str, body: bytes, timestamp: int
  ) -> dict[str, str]:
    """The headers that authenticate one request.

    Args:
      method: HTTP verb.
      target: Path and query string, exactly as sent.
      body: Request body, exactly as sent; empty when there is none.
      timestamp: Signing time, in epoch milliseconds.

    References:
      - [Authentication](https://docs.variational.io/api-specification/authentication)
    """
    message = '\n'.join(
      [
        'variational-omni-api/v1',
        self.environment,
        self.public_key,
        str(timestamp),
        method,
        target,
        hashlib.sha256(body).hexdigest(),
      ]
    )
    return {
      'x-variational-key': self.public_key,
      'x-request-timestamp-ms': str(timestamp),
      'x-variational-signature': f'0x{self.key.sign(message.encode()).hex()}',
    }
