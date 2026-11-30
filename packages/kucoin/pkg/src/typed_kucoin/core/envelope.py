"""The KuCoin response envelope and its mapping onto `typed_core` exceptions.

Every REST response is wrapped `{code, data, msg}`, and so is every trade-over-WebSocket
reply (`core/transport/trade_ws.py`), which raises through the same `raise_code`. `code == "200000"` means success, even
though the HTTP status stays 200 on API errors. `code` is a string, not an int — unlike, say,
bybit's `retCode`.

References:
  - [KuCoin API docs](https://www.kucoin.com/docs-new)
"""

from typing_extensions import Any, Mapping, NotRequired
from datetime import timedelta
import httpx

from typed_core.exceptions import ApiError, AuthError, BadRequest, RateLimited
from typed_core.validation import TypedDict, validator


class Envelope(TypedDict):
  """Every KuCoin REST response."""

  code: str
  """Result code; `"200000"` means success."""
  data: NotRequired[Any]
  """Endpoint-specific payload, present on success."""
  msg: NotRequired[str]
  """Error description, present on failure."""


validate_envelope = validator(Envelope)


class RateLimit(TypedDict, total=False):
  """KuCoin's `gw-ratelimit-*` response headers, attached as the last argument of a
  `RateLimited` so a caller can wait out the quota instead of guessing a backoff."""

  limit: int
  """`gw-ratelimit-limit`: the resource pool's quota for the current window."""
  remaining: int
  """`gw-ratelimit-remaining`: what is left of the quota."""
  reset: timedelta
  """`gw-ratelimit-reset`: time until the quota resets (sent in milliseconds)."""


def rate_limit(headers: Mapping[str, str]) -> RateLimit:
  """Read the rate-limit headers present on a response; malformed ones are left out.

  Args:
    headers: The response headers, looked up case-insensitively by `httpx`.
  """
  info = RateLimit()
  if (limit := whole(headers.get('gw-ratelimit-limit'))) is not None:
    info['limit'] = limit
  if (remaining := whole(headers.get('gw-ratelimit-remaining'))) is not None:
    info['remaining'] = remaining
  if (reset := whole(headers.get('gw-ratelimit-reset'))) is not None:
    info['reset'] = timedelta(milliseconds=reset)
  return info


def frame_rate_limit(quota: Any) -> RateLimit:
  """Read a trade-over-WebSocket reply's `userRateLimit`/`rateLimit` object, the twin of the
  REST headers; malformed fields are left out.

  Args:
    quota: The frame's `{limit, remaining, reset}` object, or anything else when absent.
  """
  info = RateLimit()
  if isinstance(quota, Mapping):
    if (limit := whole(str(quota.get('limit')))) is not None:
      info['limit'] = limit
    if (remaining := whole(str(quota.get('remaining')))) is not None:
      info['remaining'] = remaining
    if (reset := whole(str(quota.get('reset')))) is not None:
      info['reset'] = timedelta(milliseconds=reset)
  return info


def whole(value: str | None) -> int | None:
  """A header's non-negative integer value, or `None` when absent or malformed."""
  if value is not None and value.strip().isdigit():
    return int(value)


AUTH_CODES = frozenset(
  {
    '400001',
    '400002',
    '400003',
    '400004',
    '400005',
    '400006',
    '400007',
    '400011',
    '400012',
    '411100',
  }
)
"""Codes that mean the key, timestamp, signature, passphrase, IP or account itself was
rejected — from KuCoin's own published error descriptions (cross-checked against ccxt's
`kucoin.py` exceptions table, which classifies each of these as an authentication error).
`400011`/`400012` are the trade WebSocket's session-signature failures (wrong, or late)."""

RATE_LIMIT_CODES = frozenset({'429000', '429001', '429002'})
"""Codes that mean the request was throttled: the account's quota (`429000`), KuCoin's
system-wide limit (`429001`) and the trade WebSocket's per-connection limit (`429002`)."""

BAD_REQUEST_CODES = frozenset({'400100', '400200', '415000'})
"""Codes that mean the request itself was malformed."""


def raise_code(
  code: str,
  msg: str,
  payload: Any,
  *,
  headers: Mapping[str, str] | None = None,
  limits: RateLimit | None = None,
):
  """Raise the `typed_core` exception matching a non-success `code`.

  Args:
    code: The venue's own result code.
    msg: The venue's own error message.
    payload: The full envelope, attached to the exception for debugging.
    headers: The response headers; a `RateLimited` carries their `RateLimit` last.
    limits: The quota a WebSocket reply carried, used instead of `headers` when given.

  Raises:
    AuthError: Credential, signature, timestamp or account rejection.
    RateLimited: Request throttled by the venue, with a `RateLimit` as its last
      argument.
    BadRequest: Malformed request parameters.
    ApiError: Any other non-success code.
  """
  if code in AUTH_CODES:
    raise AuthError(code, msg, payload)
  if code in RATE_LIMIT_CODES:
    info = limits if limits is not None else rate_limit(headers or {})
    raise RateLimited(code, msg, payload, info)
  if code in BAD_REQUEST_CODES:
    raise BadRequest(code, msg, payload)
  raise ApiError(code, msg, payload)


def raise_http_status(response: httpx.Response):
  """Raise the `typed_core` exception matching a non-2xx HTTP status.

  Args:
    response: The unsuccessful HTTP response.

  Raises:
    AuthError: Status `401` or `403`.
    RateLimited: Status `429`, with a `RateLimit` as its last argument.
    BadRequest: Any other `4xx` status.
    ApiError: Any other unsuccessful status.
  """
  try:
    payload: Any = response.json()
  except ValueError:
    payload = response.text
  status = response.status_code
  if status in (401, 403):
    raise AuthError(status, payload)
  if status == 429:
    raise RateLimited(status, payload, rate_limit(response.headers))
  if 400 <= status < 500:
    raise BadRequest(status, payload)
  raise ApiError(status, payload)


def unwrap(response: httpx.Response) -> Any:
  """Return the `data` payload of a response, raising on either failure discriminator.

  Args:
    response: The HTTP response to unwrap.

  Raises:
    ValidationError: The body was not JSON, or not a recognizable envelope.
    ApiError: `code` was not `"200000"`, or the HTTP status was unsuccessful.
  """
  if not response.is_success:
    raise_http_status(response)
  envelope = validate_envelope(response.text)
  if envelope['code'] != '200000':
    raise_code(
      envelope['code'], envelope.get('msg', ''), envelope, headers=response.headers
    )
  return envelope.get('data')
