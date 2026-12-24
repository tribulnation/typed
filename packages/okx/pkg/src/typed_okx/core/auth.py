"""Credentials and request signing, shared by the HTTP and WebSocket transports."""

from typing_extensions import TypedDict
from dataclasses import dataclass, field
from datetime import datetime, timezone
import base64
import hashlib
import hmac
import os
import time

from typed_core.exceptions import AuthError


@dataclass(frozen=True, kw_only=True)
class Credentials:
  """An OKX API key: the key, its secret and the passphrase chosen when creating it."""

  api_key: str
  api_secret: str = field(repr=False)
  passphrase: str = field(repr=False)


def resolve_credentials(
  *, api_key: str | None, api_secret: str | None, passphrase: str | None
) -> Credentials:
  """Take each credential from its argument, or else from the environment.

  Args:
    api_key: API key; read from `OKX_API_KEY` when omitted.
    api_secret: API secret; read from `OKX_API_SECRET` when omitted.
    passphrase: API key passphrase; read from `OKX_PASSPHRASE` when omitted.

  Raises:
    AuthError: One of the three was neither passed nor found in the environment.
  """
  api_key = api_key or os.environ.get('OKX_API_KEY')
  api_secret = api_secret or os.environ.get('OKX_API_SECRET')
  passphrase = passphrase or os.environ.get('OKX_PASSPHRASE')
  if not api_key or not api_secret or not passphrase:
    raise AuthError(
      'Missing credentials: set OKX_API_KEY, OKX_API_SECRET and OKX_PASSPHRASE, pass '
      'api_key, api_secret and passphrase, or use `public=True` for public data only.'
    )
  return Credentials(api_key=api_key, api_secret=api_secret, passphrase=passphrase)


def sign(message: str, *, secret: str) -> str:
  """Base64-encoded HMAC-SHA256 of `message`, keyed by `secret`."""
  digest = hmac.new(secret.encode(), message.encode(), hashlib.sha256).digest()
  return base64.b64encode(digest).decode()


def http_timestamp() -> str:
  """The current time as HTTP requests carry it: ISO 8601, UTC, with milliseconds."""
  now = datetime.now(timezone.utc)
  return now.isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def auth_headers(
  credentials: Credentials, *, timestamp: str, method: str, target: str, body: str
) -> dict[str, str]:
  """Build the signed headers of one HTTP request.

  Args:
    credentials: API key to sign with.
    timestamp: Time of the request, as `http_timestamp` or `ws_timestamp` returns it.
    method: HTTP method, in upper case.
    target: Path and query string, exactly as sent.
    body: Request body, exactly as sent, or an empty string.
  """
  message = f'{timestamp}{method}{target}{body}'
  return {
    'OK-ACCESS-KEY': credentials.api_key,
    'OK-ACCESS-SIGN': sign(message, secret=credentials.api_secret),
    'OK-ACCESS-TIMESTAMP': timestamp,
    'OK-ACCESS-PASSPHRASE': credentials.passphrase,
  }


class LoginArgs(TypedDict):
  """Arguments of the WebSocket login operation."""

  apiKey: str
  passphrase: str
  timestamp: str
  sign: str


def ws_timestamp() -> str:
  """The current time as the WebSocket login carries it: Unix seconds, unlike HTTP."""
  return str(int(time.time()))


def login_args(credentials: Credentials) -> LoginArgs:
  """Sign one WebSocket login."""
  timestamp = ws_timestamp()
  return {
    'apiKey': credentials.api_key,
    'passphrase': credentials.passphrase,
    'timestamp': timestamp,
    'sign': sign(f'{timestamp}GET/users/self/verify', secret=credentials.api_secret),
  }
