"""Credentials and request signing."""

from dataclasses import dataclass, field
import hashlib
import hmac
import os
import time
import uuid

from .exc import AuthError


@dataclass(frozen=True, kw_only=True)
class Credentials:
  """A Bitstamp API key and its secret."""

  api_key: str
  api_secret: str = field(repr=False)
  sub_account_id: str | None = None
  """Unique ID of the sub account to act on, for a key that covers several."""


def resolve_credentials(
  *,
  api_key: str | None,
  api_secret: str | None,
  sub_account_id: str | None,
  sandbox: bool,
) -> Credentials:
  """Take the key and the secret from the arguments, or else from the environment. See
  `ClientBase.new`.
  """
  prefix = 'BITSTAMP_SANDBOX' if sandbox else 'BITSTAMP'
  api_key = api_key or os.environ.get(f'{prefix}_API_KEY')
  api_secret = api_secret or os.environ.get(f'{prefix}_API_SECRET')
  if not api_key or not api_secret:
    raise AuthError(
      f'Missing credentials: set {prefix}_API_KEY and {prefix}_API_SECRET, pass api_key '
      'and api_secret, or use `public=True` for public data only.'
    )
  return Credentials(
    api_key=api_key, api_secret=api_secret, sub_account_id=sub_account_id
  )


def auth_headers(
  credentials: Credentials,
  *,
  method: str,
  host: str,
  target: str,
  content_type: str,
  body: str,
) -> dict[str, str]:
  """Build the signed headers of one request.

  Args:
    credentials: API key to sign with.
    method: HTTP method, in upper case.
    host: Host name.
    target: Path and query string, exactly as sent.
    content_type: Content type of the body, or an empty string without a body.
    body: Request body, exactly as sent.
  """
  auth = f'BITSTAMP {credentials.api_key}'
  nonce = str(uuid.uuid4())
  timestamp = str(int(time.time() * 1000))
  message = f'{auth}{method}{host}{target}{content_type}{nonce}{timestamp}v2{body}'
  signature = hmac.new(
    credentials.api_secret.encode(), message.encode(), hashlib.sha256
  ).hexdigest()
  headers = {
    'X-Auth': auth,
    'X-Auth-Signature': signature,
    'X-Auth-Nonce': nonce,
    'X-Auth-Timestamp': timestamp,
    'X-Auth-Version': 'v2',
  }
  if credentials.sub_account_id is not None:
    headers['X-Auth-Sub-Account-Id'] = credentials.sub_account_id
  return headers
