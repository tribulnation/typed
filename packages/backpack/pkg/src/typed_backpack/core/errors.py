"""The mapping of Backpack's errors to exceptions."""

from typing_extensions import Any
import httpx
import orjson

from typed_core.exceptions import (
  ApiError,
  AuthError,
  BadRequest,
  RateLimited,
  ValidationError,
)

HTTP_CODES: dict[str, type[ApiError]] = {
  'UNAUTHORIZED': AuthError,
  'FORBIDDEN': AuthError,
  'INVALID_TWO_FACTOR_CODE': AuthError,
  'WRONG_ORGANIZATION': AuthError,
  'TOO_MANY_REQUESTS': RateLimited,
  'INVALID_ASSET': BadRequest,
  'INVALID_CLIENT_REQUEST': BadRequest,
  'INVALID_MARKET': BadRequest,
  'INVALID_ORDER': BadRequest,
  'INVALID_POSITION_ID': BadRequest,
  'INVALID_PRICE': BadRequest,
  'INVALID_QUANTITY': BadRequest,
  'INVALID_RANGE': BadRequest,
  'INVALID_SOURCE': BadRequest,
  'INVALID_SYMBOL': BadRequest,
  'RESOURCE_NOT_FOUND': BadRequest,
}
"""Every other code is an `ApiError`. Some are documented refusals, such as
`INSUFFICIENT_FUNDS`. After `TIMEOUT`, `SERVER_ERROR` or a code that Backpack does not
document, it may have executed the request."""

STATUSES: dict[int, type[ApiError]] = {
  401: AuthError,
  429: RateLimited,
}
"""For errors without a documented code. No `BadRequest`, which would say that Backpack
refused the request: a proxy may have answered."""

WS_CODES: dict[int, type[ApiError]] = {
  4003: AuthError,  # invalid signature
  4004: AuthError,  # signature expired
  4009: AuthError,  # invalid key
  4013: AuthError,  # permission denied
  4017: AuthError,  # key no longer live
  4011: RateLimited,  # too many subscribe requests
  4005: BadRequest,  # invalid market
  4006: BadRequest,  # invalid stream
  4007: BadRequest,  # invalid candle interval
  4008: BadRequest,  # invalid depth window
  4014: BadRequest,  # invalid symbol
  4015: BadRequest,  # asset renamed
}


def unwrap_http(response: httpx.Response) -> Any:
  """Return the body of an HTTP response, or raise its error.

  A body that is not JSON is returned as text, and an empty one as `None`.

  Raises:
    ApiError: The response is an error.
    ValidationError: The response is a success, but its JSON cannot be read.
  """
  is_json = response.headers.get('content-type', '').startswith('application/json')
  if response.is_success:
    if not response.content:
      return None
    try:
      return orjson.loads(response.content) if is_json else response.text
    except orjson.JSONDecodeError as e:
      raise ValidationError('Backpack sent a reply that cannot be read') from e
  by_status = STATUSES.get(response.status_code, ApiError)
  try:
    error = orjson.loads(response.content)
    code, message = error['code'], error['message']
    kind = HTTP_CODES.get(code, by_status)
  except (orjson.JSONDecodeError, KeyError, TypeError):
    raise by_status(f'HTTP {response.status_code}', response.text[:200]) from None
  raise kind(code, message, code=code)


def ws_error(error: Any) -> ApiError:
  """Build the exception for the `error` of a WebSocket reply."""
  code = error['code']
  return WS_CODES.get(code, ApiError)(code, error['message'], code=code)
