"""How Phoenix answers, and which exception each error becomes.

REST: a bare JSON body on success. An error is `{"error": "..."}`, where the text is a code
such as `missing_bearer_token` or a sentence, or plain text when a parameter cannot be read.
A `RateLimited` ends its `args` with the seconds `Retry-After` asks to wait, or `None`.

WebSocket: `{"channel": "error", "error": "...", "code": 400, "subscription": {...}}`,
without the `subscription` when Phoenix could not read it.
"""

from typing_extensions import Any, Mapping, NoReturn
from datetime import datetime, timezone
from decimal import Decimal
from email.utils import parsedate_to_datetime
import json
import re

import httpx

from .exc import ApiError, AuthError, BadRequest, RateLimited, ValidationError

CODE = re.compile(r'[a-z0-9]+(_[a-z0-9]+)+')
"""An `error` that is a code, not a sentence."""


def error_code(payload: Any) -> str | None:
  """The code an error reply carries, if any."""
  error = payload.get('error') if isinstance(payload, dict) else None
  if isinstance(error, str) and CODE.fullmatch(error):
    return error


def retry_after(response: httpx.Response) -> float | None:
  """The seconds `Retry-After` asks to wait: a number or a date."""
  value = response.headers.get('Retry-After', '')
  try:
    return max(0.0, float(value))
  except ValueError:
    pass
  try:
    date = parsedate_to_datetime(value)
  except ValueError:
    pass
  else:
    if date.tzinfo is None:
      date = date.replace(tzinfo=timezone.utc)
    return max(0.0, (date - datetime.now(timezone.utc)).total_seconds())


def raise_http_error(response: httpx.Response) -> NoReturn:
  """Raise the exception of a failed REST call.

  Raises:
    AuthError: Status `401` or `403`, or a login that must be renewed (`409`).
    RateLimited: Status `429`.
    BadRequest: Any other `4XX` but `408`.
    ApiError: Anything else. What the call asked for may have been done.
  """
  try:
    payload = json.loads(response.content)
  except ValueError:
    payload = response.text
  status, code = response.status_code, error_code(payload)
  if status in (401, 403) or code == 'authz_refresh_required':
    raise AuthError(status, payload, code=code)
  elif status == 429:
    raise RateLimited(status, payload, retry_after(response), code=code)
  elif response.is_client_error and status != 408:
    raise BadRequest(status, payload, code=code)
  else:
    raise ApiError(status, payload, code=code)


def unwrap(response: httpx.Response) -> Any:
  """The JSON body of a REST reply, its fractional numbers as `Decimal`; `None` for a `204`,
  which has none.

  Raises:
    ApiError: The call failed (see `raise_http_error`).
    ValidationError: The body is not JSON.
  """
  if not response.is_success:
    raise_http_error(response)
  if response.status_code == 204:
    return None
  try:
    return json.loads(response.content, parse_float=Decimal)
  except ValueError:
    raise ValidationError(f'Response is not JSON: {response.text[:200]!r}') from None


def raise_ws_error(reply: Mapping[str, Any]) -> NoReturn:
  """Raise the exception of a refused subscription.

  Raises:
    AuthError: Code `401` or `403`.
    RateLimited: Code `429`.
    BadRequest: Any other.
  """
  status, code = reply.get('code'), error_code(reply)
  if status in (401, 403):
    raise AuthError(status, reply, code=code)
  elif status == 429:
    raise RateLimited(status, reply, None, code=code)
  else:
    raise BadRequest(status, reply, code=code)
