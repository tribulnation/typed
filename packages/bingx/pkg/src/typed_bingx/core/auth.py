"""Credentials and request signing."""

from typing_extensions import Mapping
from dataclasses import dataclass, field
import hashlib
import hmac
import os

from typed_core.exceptions import AuthError


@dataclass(frozen=True, kw_only=True)
class Credentials:
  """A BingX API key and its secret."""

  api_key: str
  api_secret: str = field(repr=False)


def resolve_credentials(*, api_key: str | None, api_secret: str | None) -> Credentials:
  """Take each credential from its argument, or else from the environment.

  Args:
    api_key: API key; read from `BINGX_API_KEY` when omitted.
    api_secret: API secret; read from `BINGX_API_SECRET` when omitted.

  Raises:
    AuthError: One of them was neither passed nor found in the environment.
  """
  api_key = api_key or os.environ.get('BINGX_API_KEY')
  api_secret = api_secret or os.environ.get('BINGX_API_SECRET')
  if not api_key or not api_secret:
    raise AuthError(
      'Missing credentials: set BINGX_API_KEY and BINGX_API_SECRET, pass api_key and '
      'api_secret, or use `public=True` for public data only.'
    )
  return Credentials(api_key=api_key, api_secret=api_secret)


def sign(params: Mapping[str, str], *, secret: str) -> str:
  """Hex-encoded HMAC-SHA256 of the parameters, sorted by name and not URL-encoded.

  Args:
    params: Every parameter of the request, `timestamp` included, as text.
    secret: API secret.

  References:
    - [Signature authentication](https://developers.bingx.com/api-docs/en?view=docs&id=sign-auth)
  """
  message = '&'.join(f'{name}={params[name]}' for name in sorted(params))
  return hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest()
