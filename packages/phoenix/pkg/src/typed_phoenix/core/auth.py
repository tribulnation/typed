"""The wallet's key, and the login session it opens."""

from typing_extensions import TYPE_CHECKING, Mapping, TypedDict
from dataclasses import dataclass, field
import asyncio
import os
import time

from typed_core.http import HttpClient
from typed_core.validation import validator

from .envelope import unwrap
from .exc import AuthError

if TYPE_CHECKING:
  from solders.keypair import Keypair

EXPIRY_MARGIN = 60
"""Seconds before its expiry at which a token is no longer used."""
TOKEN_ERRORS = frozenset(
  {
    'access_jti_mismatch',
    'access_token_expired',
    'authz_refresh_required',
    'invalid_access_token',
    'session_missing',
  }
)
"""Error codes that refuse the token itself: nothing ran, and a new login may solve it."""


def parse_key(private_key: str) -> 'Keypair':
  """Parse a base58 Solana keypair.

  Raises:
    AuthError: It is malformed.
  """
  from solders.keypair import Keypair

  try:
    return Keypair.from_base58_string(private_key.strip())
  except ValueError:
    pass
  # Raised out here, so that no traceback quotes the key.
  raise AuthError('Invalid private key: expected a 64-byte Solana keypair in base58')


@dataclass(frozen=True, kw_only=True)
class Credentials:
  """The wallet a client acts for, and the key that signs for it."""

  key: 'Keypair | None' = field(default=None, repr=False)
  """`None` for a read-only or public client."""
  authority: str | None = None
  """Address of the wallet that owns the trader account. Not the key's own address when the
  key is a position authority."""

  @property
  def signer(self) -> str | None:
    """The key's own address."""
    if self.key is not None:
      return str(self.key.pubkey())


def resolve_credentials(
  *, private_key: str | None, authority: str | None
) -> Credentials:
  """Take the credentials given, or without any the environment's (`PHOENIX_PRIVATE_KEY` and
  `PHOENIX_AUTHORITY`). The two are never mixed.

  Raises:
    AuthError: There are none, or the key is malformed.
  """
  if private_key is None and authority is None:
    private_key = os.environ.get('PHOENIX_PRIVATE_KEY')
    authority = os.environ.get('PHOENIX_AUTHORITY')
  key = parse_key(private_key) if private_key else None
  if not authority and key is not None:
    authority = str(key.pubkey())
  if not authority:
    raise AuthError(
      'No credentials: pass `private_key` or `authority`, set PHOENIX_PRIVATE_KEY or '
      'PHOENIX_AUTHORITY, or build the client with `public=True`'
    )
  return Credentials(key=key, authority=authority)


class Nonce(TypedDict):
  """The message to sign to log in."""

  nonce_id: str
  message: str


class Login(TypedDict):
  """The answer to a login."""

  access_token: str
  expires_in: int
  """Seconds."""


@dataclass(kw_only=True)
class Session:
  """Logs in with the key when a call first needs it, and again when the token expires."""

  base_url: str
  http: HttpClient
  key: 'Keypair | None' = field(repr=False)
  token: str | None = field(default=None, init=False, repr=False)
  expires: float = field(default=0, init=False)
  """When to stop using the token, on the monotonic clock."""
  lock: asyncio.Lock = field(default_factory=asyncio.Lock, init=False, repr=False)

  def headers(self) -> Mapping[str, str]:
    """The header that carries the token, or nothing without a usable one."""
    if self.token is not None and time.monotonic() < self.expires:
      return {'Authorization': f'Bearer {self.token}'}
    else:
      return {}

  async def login(self) -> Mapping[str, str]:
    """`headers`, logging in first if there is no usable token.

    Raises:
      AuthError: The client has no key, or Phoenix refused the login.
      NetworkError: Phoenix could not be reached.
    """
    if self.key is None:
      raise AuthError('This call needs a login: build the client with `private_key`')
    async with self.lock:
      if not self.headers():
        await self.renew(self.key)
      return self.headers()

  async def renew(self, key: 'Keypair'):
    """Get a new token: sign the message Phoenix sends."""
    wallet = str(key.pubkey())
    nonce = validator(Nonce).python(
      unwrap(
        await self.http.request(
          'GET',
          f'{self.base_url}/v1/auth/nonce',
          params={'wallet_pubkey': wallet},
        )
      )
    )
    body = {
      'wallet_pubkey': wallet,
      'signature': str(key.sign_message(nonce['message'].encode())),
      'nonce_id': nonce['nonce_id'],
    }
    started = time.monotonic()
    login = validator(Login).python(
      unwrap(
        await self.http.request(
          'POST', f'{self.base_url}/v1/auth/login/wallet', json=body
        )
      )
    )
    self.token = login['access_token']
    self.expires = started + login['expires_in'] - EXPIRY_MARGIN

  def forget(self, headers: Mapping[str, str]):
    """Drop the token that `headers` carry, unless it was renewed since."""
    if headers == self.headers():
      self.token = None
