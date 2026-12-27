"""Credentials and request signing, shared by the HTTP and WebSocket transports."""

from typing_extensions import TypedDict
from dataclasses import dataclass, field
import hashlib
import hmac
import os
import time

from typed_core.exceptions import AuthError


@dataclass(frozen=True, kw_only=True)
class Credentials:
  """A Gate API v4 key and its secret."""

  api_key: str
  api_secret: str = field(repr=False)


def resolve_credentials(*, api_key: str | None, api_secret: str | None) -> Credentials:
  """Take each credential from its argument, or else from the environment.

  Args:
    api_key: API key; read from `GATE_API_KEY` when omitted.
    api_secret: API secret; read from `GATE_API_SECRET` when omitted.

  Raises:
    AuthError: One of them was neither passed nor found in the environment.
  """
  api_key = api_key or os.environ.get('GATE_API_KEY')
  api_secret = api_secret or os.environ.get('GATE_API_SECRET')
  if not api_key or not api_secret:
    raise AuthError(
      'Missing credentials: set GATE_API_KEY and GATE_API_SECRET, pass api_key and '
      'api_secret, or use `public=True` for public data only.'
    )
  return Credentials(api_key=api_key, api_secret=api_secret)


def sign(message: str, *, secret: str) -> str:
  """Hexadecimal HMAC-SHA512 of `message`, keyed by `secret`."""
  return hmac.new(secret.encode(), message.encode(), hashlib.sha512).hexdigest()


def timestamp() -> int:
  """The current time in Unix seconds. Gate rejects one more than a minute off its own."""
  return int(time.time())


def auth_headers(
  credentials: Credentials,
  *,
  timestamp: int,
  method: str,
  path: str,
  query: str,
  body: bytes,
) -> dict[str, str]:
  """Build the signed headers of one HTTP request.

  Args:
    credentials: API key to sign with.
    timestamp: Time of the request.
    method: HTTP method, in upper case.
    path: Full path, including `/api/v4`.
    query: Query string before URL encoding.
    body: Request body, exactly as sent.
  """
  digest = hashlib.sha512(body).hexdigest()
  message = f'{method}\n{path}\n{query}\n{digest}\n{timestamp}'
  return {
    'KEY': credentials.api_key,
    'Timestamp': str(timestamp),
    'SIGN': sign(message, secret=credentials.api_secret),
  }


def event_signature(
  credentials: Credentials, *, timestamp: int, channel: str, event: str
) -> str:
  """Sign a subscription, or a login to the CrossEx WebSocket."""
  message = f'channel={channel}&event={event}&time={timestamp}'
  return sign(message, secret=credentials.api_secret)


class LoginPayload(TypedDict):
  """Payload of the login that WebSocket operations need."""

  api_key: str
  signature: str
  timestamp: str


def login_payload(
  credentials: Credentials, *, timestamp: int, channel: str
) -> LoginPayload:
  """Sign the login of one WebSocket connection."""
  # The empty line stands for the parameters, which a login has none of.
  message = f'api\n{channel}\n\n{timestamp}'
  return {
    'api_key': credentials.api_key,
    'signature': sign(message, secret=credentials.api_secret),
    'timestamp': str(timestamp),
  }
