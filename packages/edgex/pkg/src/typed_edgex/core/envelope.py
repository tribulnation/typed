"""edgeX's response envelope, `{code, data, msg, errorParam, ...}`, and its mapping onto
`typed_core` exceptions.

Success is `code: "SUCCESS"`, and the core returns `data`. Anything else is an error, on a
`2xx` as well as on a `4xx`/`5xx`. An unknown path is a `404` with an empty body.
"""

from typing_extensions import Any
from decimal import Decimal
import json

import httpx

from .exc import ApiError, AuthError, BadRequest, RateLimited, ValidationError

RATE_LIMIT_CODES = frozenset({'RATE_LIMIT_EXCEEDED', 'CREATE_ORDER_RATE_LIMIT_EXCEED'})
"""Too many requests, and too many new orders."""
AUTH_CODES = frozenset({'SIGNATURE_ERROR', 'GATEWAY_HEADER_REQUIRED'})
"""Rejected signature, and missing authentication headers (sent with HTTP `400`)."""


def decode(text: str | bytes) -> Any:
  """Decode JSON, non-integer numbers as `Decimal`.

  Raises:
    ValidationError: The text is not JSON.
  """
  try:
    return json.loads(text, parse_float=Decimal)
  except ValueError as e:
    raise ValidationError(f'Response is not JSON: {text[:200]!r}') from e


def error(status: int, payload: Any) -> ApiError:
  """The exception a failed response stands for.

  Args:
    status: HTTP status code.
    payload: The decoded envelope, or the raw text when the body is not one.
  """
  code = payload.get('code') if isinstance(payload, dict) else None
  if status in (401, 403) or code in AUTH_CODES:
    return AuthError(status, payload, code=code)
  elif status == 429 or code in RATE_LIMIT_CODES:
    return RateLimited(status, payload, code=code)
  elif not code or status == 408 or status >= 500:
    # Perhaps a proxy's answer: edgeX may have carried out the request.
    return ApiError(status, payload, code=code)
  else:
    return BadRequest(status, payload, code=code)


def unwrap(response: httpx.Response) -> Any:
  """Return a successful envelope's `data`.

  Raises:
    AuthError: Missing or rejected credentials or signature.
    RateLimited: Too many requests.
    BadRequest: edgeX rejected the request, with a code of its own.
    ApiError: Server-side failure, or an answer without edgeX's code: the request may have
      been carried out.
    ValidationError: A successful response is not an envelope.
  """
  try:
    payload = decode(response.text)
  except ValidationError:
    if response.is_success:
      raise
    raise error(response.status_code, response.text) from None
  if not response.is_success:
    raise error(response.status_code, payload)
  if not isinstance(payload, dict) or 'code' not in payload:
    raise ValidationError(f'Response is not an edgeX envelope: {payload!r}')
  if payload['code'] != 'SUCCESS':
    raise error(response.status_code, payload)
  return payload.get('data')
