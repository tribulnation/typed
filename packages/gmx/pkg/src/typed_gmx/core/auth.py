"""The wallet a client signs orders with. Nothing else needs one: every read is public."""

import os

from eth_account import Account
from eth_account.signers.local import LocalAccount

from .exc import AuthError

PRIVATE_KEY_ENV = 'GMX_PRIVATE_KEY'

Wallet = str | LocalAccount
"""A private key, as hex, or an `eth_account` account."""


def resolve_account(wallet: Wallet | None, *, public: bool) -> LocalAccount | None:
  """The account to sign with, read from `GMX_PRIVATE_KEY` when not passed.

  Raises:
    ValueError: `public` is true and a wallet was passed too.
    AuthError: No wallet was found, or its key is invalid.
  """
  if not public:
    if wallet is None:
      wallet = os.environ.get(PRIVATE_KEY_ENV)
    if not wallet:
      raise AuthError(
        f'No wallet: pass `private_key`, set {PRIVATE_KEY_ENV}, or build with '
        '`public=True` for reads only.'
      )
    if isinstance(wallet, str):
      try:
        return Account.from_key(wallet)
      except Exception:
        pass  # the original error can quote the key
      raise AuthError('The private key is not valid')
    else:
      return wallet
  elif wallet is not None:
    raise ValueError('`public=True` builds a client without a wallet: drop one')
