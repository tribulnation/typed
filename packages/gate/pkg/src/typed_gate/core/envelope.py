"""Decoding of Gate's replies, and the mapping of its errors to exceptions."""

from typing_extensions import Any
from decimal import Decimal
import json

import httpx

from typed_core.exceptions import (
  ApiError,
  AuthError,
  BadRequest,
  RateLimited,
  ValidationError,
)

AUTH_CODES = frozenset(
  {
    *('INVALID_CREDENTIALS', 'INVALID_KEY', 'INVALID_SIGNATURE', 'IP_FORBIDDEN'),
    *(
      '401',
      '403',
      'READ_ONLY',
      'MISSING_REQUIRED_HEADER',
      'REQUEST_EXPIRED',
      'ACCOUNT_LOCKED',
    ),
    *('FORBIDDEN', 'AUTHENTICATION_FAILED', 'AUTH_FAILED', 'LOGIN_FAILED'),
    '4',  # subscription
    *('100002', '100006'),  # CrossEx
    *('40100', '40101', '40102', '40103', '40300', '40301', '40304'),  # CFD and stocks
  }
)
"""The key, its signature or its permissions were rejected."""

RATE_LIMIT_CODES = frozenset(
  {
    *('TOO_MANY_REQUESTS', 'TOO_FAST'),
    '42901',  # CFD and stocks
    '1000112',  # CrossEx
  }
)
"""Too many requests."""

BAD_REQUEST_CODES = frozenset(
  {
    *('INVALID_PARAM_VALUE', 'INVALID_PARAM', 'INVALID_PROTOCOL', 'INVALID_ARGUMENT'),
    *('INVALID_REQUEST_BODY', 'MISSING_REQUIRED_PARAM', 'BAD_REQUEST', 'NOT_FOUND'),
    *('INVALID_CONTENT_TYPE', 'NOT_ACCEPTABLE', 'METHOD_NOT_ALLOWED'),
    *('INVALID_PRECISION', 'INVALID_CURRENCY', 'INVALID_CURRENCY_PAIR'),
    *('INVALID_CLIENT_ORDER_ID', 'CONTRACT_NOT_FOUND', 'SYMBOL_NOT_EXISTS'),
    *('COMMON_PARAM_BIND_ERROR', '400'),
    *('1', '2'),  # subscription
    *('40000', '40104', '40201', '40202', '40203', '40205'),  # CFD and stocks
    *('100001', '1000100', '1000101', *(f'100000{n}' for n in range(9))),  # CrossEx
  }
)
"""The request is malformed, has a wrong value, or names something that does not exist."""

UNSETTLED_CODES = frozenset(
  {
    *(
      'INTERNAL',
      'SERVER_ERROR',
      'INTERNAL_SERVER_ERROR',
      'SERVER_TIMEOUT',
      'TOO_BUSY',
    ),
    *('100004', '100007'),  # CrossEx: timeout and network error
    '40800',  # CFD and stocks: timeout
    *('ORDER_EXISTS', 'DUPLICATE_REQUEST', 'REPEATED_CREATION'),
    'TRADE_ORDER_DUPLICATE_ERROR',
    *('71100049', '71100051'),  # OTC: still in progress, and identifier already used
  }
)
"""Gate failed, or already got an earlier request with this identifier: something may have been
executed."""

STATUS_ERRORS: dict[int, type[ApiError]] = {401: AuthError, 429: RateLimited}
"""Exceptions for the HTTP statuses that tell what happened without a known code."""


def loads(data: str | bytes) -> Any:
  """Decode JSON, keeping every number with decimals exact."""
  return json.loads(data, parse_float=Decimal)


def error(
  code: str, *args: object, status: int = 200, pending: bool = False
) -> ApiError:
  """Build the exception for an error. It has no `code` if the request may have been executed.

  Args:
    code: Gate's error label or, where it sends none, its numeric code; empty if it sent
      neither. Kept as the exception's `code`.
    args: Message and context to show in the exception.
    status: HTTP status, which decides for a code that is not listed here.
    pending: Whether Gate said that it does not know the result yet.
  """
  if code in AUTH_CODES:
    kind = AuthError
  elif code in RATE_LIMIT_CODES:
    kind = RateLimited
  elif code in BAD_REQUEST_CODES:
    kind = BadRequest
  else:
    kind = STATUS_ERRORS.get(status, ApiError)
  unsettled = (
    pending
    or code in UNSETTLED_CODES
    or (len(code) == 5 and code.startswith('5'))  # CFD and stocks: server errors
    or (kind is ApiError and status >= 500)
  )
  return kind(code, *args, code=None if unsettled else code or None)


def reported(code: str, body: dict[str, Any], *, status: int) -> ApiError:
  """Build the exception for a body that reports an error, with the `data` it has.

  The bots say in `data` whether the result still has to be checked, and which strategy it is.
  """
  number, data = body.get('code'), body.get('data')
  known = data if isinstance(data, dict) else {}
  if isinstance(number, int) and 500 <= number < 600:
    status = number
  if known.get('operation_status') == 'rejected' and status >= 500:
    status = 400
  pending = (
    known.get('operation_status') == 'pending' or known.get('recovery_required') is True
  )
  message = body.get('message') or body.get('Message') or body.get('detail') or ''
  details = [data] if data else []
  return error(code, message, *details, status=status, pending=pending)


def body_error(body: Any, *, status: int) -> ApiError | None:
  """The exception for an HTTP body that reports an error, or `None` if it does not.

  Some products answer errors with status 200, and the bots also send a `label` on success,
  next to a `code` of 200.
  """
  if isinstance(body, dict) and body.get('code') not in (0, 200):
    label = body.get('label') or body.get('Label')
    if label:
      return reported(label, body, status=status)


def unwrap_http(response: httpx.Response, *, envelope: bool) -> Any:
  """Return the body of an HTTP response, or raise its error.

  Args:
    response: The HTTP response.
    envelope: Whether the endpoint wraps its reply in an object, whose `data` is returned.

  Raises:
    ApiError: The response is an error. One without a `code` does not prove that Gate refused
      the request.
    ValidationError: The response succeeded, but it cannot be read.
  """
  status = response.status_code
  try:
    body = loads(response.content) if response.content else None
  except ValueError as e:
    if response.is_success:
      raise ValidationError('Gate sent a response that is not JSON') from e
    kind = STATUS_ERRORS.get(status, ApiError)
    raise kind(f'HTTP {status} without an error from Gate') from None
  if (exc := body_error(body, status=status)) is not None:
    raise exc
  if isinstance(body, dict) and (envelope or not response.is_success):
    if (code := body.get('code')) not in (None, 0, 200):
      raise reported(str(code), body, status=status)
  if not response.is_success:
    raise STATUS_ERRORS.get(status, ApiError)(f'HTTP {status}', body)
  if not envelope:
    return body
  if not isinstance(body, dict):
    raise ValidationError('Gate sent a response without its envelope', body)
  return body.get('data')
