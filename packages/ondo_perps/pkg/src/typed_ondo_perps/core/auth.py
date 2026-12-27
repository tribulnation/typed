"""Credentials: an API key, which signs, and the token of a wallet login."""

from typing_extensions import Self
from dataclasses import dataclass, field
import hashlib
import hmac
import os

from .exc import AuthError
from .types import timestamp_millis

LOGIN_MESSAGE = 'ondo_perps_ws_login'
"""What a WebSocket login signs, after the timestamp."""


@dataclass(frozen=True)
class ApiKey:
  """An API key and its secret, both with their `ondoKeyId_` and `ondoApiSecret_` prefixes."""

  id: str
  secret: str = field(repr=False)

  def sign(self, message: bytes) -> str:
    """The hex HMAC-SHA256 of `message`."""
    return hmac.new(self.secret.encode(), message, hashlib.sha256).hexdigest()

  def headers(self, method: str, target: bytes, body: bytes) -> dict[str, str]:
    """The headers that sign one request.

    Args:
      method: HTTP verb, in uppercase.
      target: Path and query, exactly as sent.
      body: Body, exactly as sent.
    """
    timestamp = str(timestamp_millis.now())
    return {
      'ONDO-KEY-ID': self.id,
      'ONDO-TIMESTAMP': timestamp,
      'ONDO-SIGN': self.sign(f'{timestamp}{method}'.encode() + target + body),
    }

  def login(self) -> dict[str, str]:
    """The arguments of a WebSocket login."""
    timestamp = str(timestamp_millis.now())
    return {
      'key': self.id,
      'time': timestamp,
      'sign': self.sign(f'{timestamp}{LOGIN_MESSAGE}'.encode()),
    }


@dataclass(frozen=True)
class Credentials:
  """What a client can authenticate with."""

  api_key: ApiKey | None = None
  """Signs every call but the ones that need `token`."""
  token: str | None = field(default=None, repr=False)
  """The token of a wallet login, for the calls that refuse API keys."""

  def require_api_key(self) -> ApiKey:
    """The API key.

    Raises:
      AuthError: The client has none.
    """
    if self.api_key is None:
      raise AuthError('This call needs an API key: build the client with one.')
    return self.api_key

  def require_token(self) -> str:
    """The login token.

    Raises:
      AuthError: The client has none.
    """
    if self.token is None:
      raise AuthError(
        'This call refuses API keys: log in with a wallet and build the client with `token`.'
      )
    return self.token

  @classmethod
  def resolve(
    cls, *, api_key: str | None, api_secret: str | None, token: str | None, prefix: str
  ) -> Self:
    """Credentials from the arguments, or an API key from the environment
    (`<prefix>_API_KEY` and `<prefix>_API_SECRET`) when there are none.

    Raises:
      AuthError: Nothing was found, or only one half of the API key.
    """
    if api_key is None and api_secret is None and token is None:
      api_key = os.environ.get(f'{prefix}_API_KEY')
      api_secret = os.environ.get(f'{prefix}_API_SECRET')
    if api_key and api_secret:
      return cls(ApiKey(api_key, api_secret), token)
    elif token and not (api_key or api_secret):
      return cls(token=token)
    else:
      raise AuthError(
        f'No credentials: pass `api_key` and `api_secret`, set {prefix}_API_KEY and '
        f'{prefix}_API_SECRET, or build with `public=True`.'
      )
