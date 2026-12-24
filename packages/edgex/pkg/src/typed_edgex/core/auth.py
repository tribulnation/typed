"""Credentials, and the HMAC signature every private request and the private stream carry.

The API key, secret and passphrase authenticate; the signer key also signs orders and
margin-mode changes; the wallet key signs transfers and withdrawals. All but the wallet key
come from edgeX's API Management page.
"""

from typing_extensions import Any
from dataclasses import dataclass, field
import base64
import hashlib
import hmac
import os

from eth_account import Account
from eth_account.signers.local import LocalAccount

from .exc import AuthError


@dataclass(frozen=True, kw_only=True)
class Credentials:
  """What private calls authenticate and sign with."""

  account_id: str
  """The edgeX account the API key belongs to."""
  api_key: str = field(repr=False)
  api_secret: str = field(repr=False)
  passphrase: str = field(repr=False)
  signer: LocalAccount | None = field(default=None, repr=False)
  """Signs orders, amendments and margin-mode changes."""
  wallet: LocalAccount | None = field(default=None, repr=False)
  """Signs transfers and withdrawals; only a key passed as `wallet_private_key`."""

  def headers(
    self, *, method: str, path: str, body: str, timestamp: int
  ) -> dict[str, str]:
    """The authentication headers of one request.

    Args:
      method: HTTP verb.
      path: URL path, without the query string.
      body: The request's fields, as `signed_text` writes them.
      timestamp: Epoch milliseconds.
    """
    key = base64.b64encode(self.api_secret.encode())
    message = f'{timestamp}{method}{path}{body}'.encode()
    return {
      'X-edgeX-Api-Key': self.api_key,
      'X-edgeX-Passphrase': self.passphrase,
      'X-edgeX-Timestamp': str(timestamp),
      'X-edgeX-Signature': hmac.new(key, message, hashlib.sha256).hexdigest(),
    }

  def require_signer(self) -> LocalAccount:
    """The signer key.

    Raises:
      AuthError: The client has none.
    """
    if self.signer is None:
      raise AuthError(
        'This call is signed: set EDGEX_SIGNER_PRIVATE_KEY or pass `signer_private_key`.'
      )
    return self.signer

  def require_wallet(self) -> LocalAccount:
    """The wallet key: the one passed, else `EDGEX_WALLET_PRIVATE_KEY`, read for this call
    and not kept.

    Raises:
      AuthError: There is none, or the variable is malformed.
    """
    if self.wallet is not None:
      return self.wallet
    elif key := os.environ.get('EDGEX_WALLET_PRIVATE_KEY'):
      return load_key(key, name='EDGEX_WALLET_PRIVATE_KEY')
    else:
      raise AuthError(
        'This call is signed by the wallet: set EDGEX_WALLET_PRIVATE_KEY or pass `wallet_private_key`.'
      )


def signed_text(value: Any) -> str:
  """Write a JSON value the way edgeX signs it: an object as `key=value` pairs sorted by key
  and joined by `&`, a list as its items joined by `&`, a scalar as its text.
  """
  if value is None:
    return ''
  elif isinstance(value, bool):
    return 'true' if value else 'false'
  elif isinstance(value, dict):
    return '&'.join(f'{key}={signed_text(value[key])}' for key in sorted(value))
  elif isinstance(value, list):
    return '&'.join(map(signed_text, value))
  else:
    return str(value)


def load_key(private_key: str, *, name: str) -> LocalAccount:
  """Load an EVM private key, never repeating it in an error.

  Raises:
    AuthError: The key is malformed.
  """
  try:
    return Account.from_key(private_key)
  except Exception:
    raise AuthError(f'{name} is not a valid private key') from None


def resolve_credentials(
  *,
  account_id: str | None,
  api_key: str | None,
  api_secret: str | None,
  passphrase: str | None,
  signer_private_key: str | None,
  wallet_private_key: str | None,
) -> Credentials:
  """Resolve credentials from arguments first and `EDGEX_*` environment variables second.

  The signer's variable is read only when the API key comes from the environment too, and
  the wallet's never: `Credentials.require_wallet` reads it when a call needs it.

  Raises:
    AuthError: One of the four required values is missing, or a private key is malformed.
  """
  required = {
    'EDGEX_ACCOUNT_ID': account_id,
    'EDGEX_API_KEY': api_key,
    'EDGEX_API_SECRET': api_secret,
    'EDGEX_PASSPHRASE': passphrase,
  }
  values = {
    name: os.environ.get(name, '') if value is None else value
    for name, value in required.items()
  }
  if missing := [name for name, value in values.items() if not value]:
    raise AuthError(
      f'Missing credentials: set {", ".join(missing)}, pass them, or build with `public=True`.'
    )
  signer = signer_private_key
  if signer is None and api_key is None:
    signer = os.environ.get('EDGEX_SIGNER_PRIVATE_KEY')
  return Credentials(
    account_id=values['EDGEX_ACCOUNT_ID'],
    api_key=values['EDGEX_API_KEY'],
    api_secret=values['EDGEX_API_SECRET'],
    passphrase=values['EDGEX_PASSPHRASE'],
    signer=load_key(signer, name='EDGEX_SIGNER_PRIVATE_KEY') if signer else None,
    wallet=None
    if wallet_private_key is None
    else load_key(wallet_private_key, name='EDGEX_WALLET_PRIVATE_KEY'),
  )
