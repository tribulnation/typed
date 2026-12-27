"""Ondo Perps' response envelope, `{success, result, pageInfo, error, error_code}`, and how
its errors map onto `typed_core` exceptions."""

from typing_extensions import Any, Literal, NoReturn
from decimal import Decimal
import json

import httpx

from .exc import ApiError, AuthError, BadRequest, RateLimited, ValidationError

UNKNOWN_OUTCOMES = frozenset(
  {
    'service_unavailable',
    'unknown_outcome',
    'withdrawal_failed',
    'withdrawal_system_error',
  }
)
"""Codes of a `4xx` that don't prove a refusal: the operation may have run."""


def raise_error(status: int, payload: Any) -> NoReturn:
  """Raise the exception for a failed call.

  Raises:
    AuthError: Status `401` or `403`.
    RateLimited: Status `429`.
    BadRequest: Any other `4xx` in the venue's envelope: it was refused.
    ApiError: Anything else, such as `503 unknown_outcome` or a proxy's reply. The
      operation may have run.
  """
  # A proxy's own reply has no `success`, and says nothing about the operation.
  refused = isinstance(payload, dict) and payload.get('success') is False
  code = payload.get('error_code') if refused else None
  if status in (401, 403):
    raise AuthError(status, payload, code=code)
  elif status == 429:
    raise RateLimited(status, payload, code=code)
  elif refused and status < 500 and code not in UNKNOWN_OUTCOMES:
    raise BadRequest(status, payload, code=code)
  else:
    raise ApiError(status, payload, code=code)


def unwrap(
  response: httpx.Response, *, envelope: Literal['frame', 'empty'] | None
) -> Any:
  """The `result` of a call, the text of a CSV export, or the whole body of the few calls
  that answer without an envelope.

  Args:
    response: The HTTP response.
    envelope: How the call answers (see `Meta.envelope`).

  Raises:
    ApiError: The call failed (see `raise_error`).
    ValidationError: A successful body is not JSON.
  """
  if response.is_success and response.headers.get('content-type', '').startswith(
    'text/csv'
  ):
    return response.text
  try:
    payload = json.loads(response.text, parse_float=Decimal)
  except ValueError:
    if response.is_success:
      raise ValidationError(f'Response is not JSON: {response.text[:200]!r}') from None
    raise_error(response.status_code, response.text)
  enveloped = isinstance(payload, dict) and 'success' in payload
  if not response.is_success or (enveloped and payload['success'] is False):
    raise_error(response.status_code, payload)
  if envelope == 'frame' or not enveloped:
    return payload
  elif envelope == 'empty':
    return payload.get('result') or None
  else:
    return payload.get('result')
