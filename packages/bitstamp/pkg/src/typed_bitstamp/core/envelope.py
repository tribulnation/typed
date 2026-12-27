"""Bitstamp's error responses and their mapping to exceptions.

A successful response is the payload itself, without an envelope.
"""

from typing_extensions import Any
from decimal import Decimal
import json
import re

import httpx

from .exc import ApiError, AuthError, BadRequest, RateLimited, ValidationError

RESPONSE_CODE = re.compile(r'([45]\d\d)\.\d{3}')
"""A `response_code` such as `400.009`, which starts with the HTTP status it stands for."""

RATE_LIMIT_CODES = frozenset({'400.002', '400.067', '400.068'})
"""Too many requests, by the client or on the market."""

SERVER_CODES = frozenset({'API5005', 'API5011', 'API5502'})
"""Failures on Bitstamp's side, although they come with HTTP status 400."""


def error(payload: Any, *, status: int) -> ApiError:
  """Build the exception for an error response.

  Args:
    payload: The response body, kept whole in the exception.
    status: HTTP status, which classifies the errors without a `response_code`.
  """
  code: str | None = None
  if isinstance(payload, dict):
    code = payload.get('response_code') or payload.get('code')
  if code is not None:
    code = str(code)
  if code and (match := RESPONSE_CODE.fullmatch(code)):
    kind = int(match[1])
  else:
    kind = status
  if code in RATE_LIMIT_CODES or kind == 429:
    return RateLimited(status, payload, code=code)
  elif (
    (code or '').startswith('API00')
    or kind == 401
    or (status == 403 and isinstance(payload, dict) and not code)
  ):
    return AuthError(status, payload, code=code)
  elif code and kind in (400, 404, 405, 410) and code not in SERVER_CODES:
    # Without a code it may come from a proxy, which does not prove a refusal.
    return BadRequest(status, payload, code=code)
  else:
    return ApiError(status, payload, code=code)


def is_error(payload: Any) -> bool:
  """Whether the body of a response with a successful HTTP status reports an error."""
  return isinstance(payload, dict) and (
    payload.get('status') == 'error'
    or 'error' in payload
    or RESPONSE_CODE.fullmatch(str(payload.get('response_code'))) is not None
  )


def unwrap(response: httpx.Response) -> Any:
  """Return the payload of a response, `None` if it has no body, or raise its error.

  Args:
    response: The HTTP response.

  Raises:
    ApiError: The response is an error.
    ValidationError: The response succeeded, but is not JSON.
  """
  try:
    payload = (
      json.loads(response.content, parse_float=Decimal) if response.content else None
    )
  except ValueError:
    if response.is_success:
      raise ValidationError(f'Expected JSON, got {response.text!r}') from None
    payload = response.text
  if not response.is_success or is_error(payload):
    raise error(payload, status=response.status_code)
  return payload
