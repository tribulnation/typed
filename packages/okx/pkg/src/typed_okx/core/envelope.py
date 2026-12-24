"""OKX's response envelope and the mapping of its error codes to exceptions."""

from typing_extensions import Any, NotRequired
import httpx

from typed_core.exceptions import (
  ApiError,
  AuthError,
  BadRequest,
  RateLimited,
  ValidationError,
)
from typed_core.validation import TypedDict, validator

from .sbe import decode


class Envelope(TypedDict):
  """Wrapper of every HTTP response and every reply to a WebSocket operation."""

  code: str | int
  """`"0"` on success. An integer on an unknown route."""
  msg: str
  data: NotRequired[Any]
  """Missing from some errors."""


validate_envelope = validator(Envelope)

AUTH_CODES = frozenset(
  {
    *(str(code) for code in range(50100, 50115)),  # API key, signature and headers
    *('50035', '50118', '50119', '50120', '50121', '50123'),  # key permissions and IP
    *('59500', '59506', '59604'),  # needs the main account's key
    *('60004', '60005', '60006', '60007', '60009', '60024', '60032'),  # failed login
    *('60011', '60034', '64003'),  # login or a higher fee tier required
  }
)
"""The key, its signature or its permissions were rejected."""

RATE_LIMIT_CODES = frozenset(
  {
    *('50011', '50013', '50040', '50061', '51113', '52924', '58102'),
    *('60014', '60023'),
  }
)
"""Too many requests, or the system asks to slow down."""

BAD_REQUEST_CODES = frozenset(
  {
    *('50000', '50002', '50005', '50006', '50014', '50015', '50016', '50024'),
    *('50025', '50039', '50044', '50076', '50077', '50115'),
    *('51000', '51001', '51002', '51003', '51346', '51406', '51501', '58114', '59105'),
    *('60008', '60012', '60013', '60018', '60019', '60027', '60028', '60033'),
    *('64000', '64001', '64002', '64004'),
  }
)
"""The request is malformed, has a wrong value, or names something that does not exist."""

UNKNOWN_OUTCOME_CODES = frozenset(
  {
    *('50004', '51054', '51149', '51412', '52912'),  # timed out
    *('50001', '50013', '50026', '52910', '52911', '52923', '64007'),  # failed or busy
    # Identifier used by an earlier request.
    *('50071', '51016', '51065', '51068', '51784', '52909', '52925'),
  }
)
"""The request, or an earlier one with the same identifier, may have been executed. HTTP
status 400, which comes with `50004`, does not mean that the request was wrong."""

STATUS_ERRORS: dict[int, type[ApiError]] = {401: AuthError, 429: RateLimited}
"""Exceptions for the HTTP statuses that tell what happened without a known code."""


def error(code: str, *args: object, status: int = 200) -> ApiError:
  """Build the exception for an error code.

  Args:
    code: OKX's error code, kept as the exception's `code`.
    args: Message and context to show in the exception.
    status: HTTP status. It only matters for a code that is not listed here, and then only if it
      is 401 or 429: no other one proves that OKX refused the request.
  """
  if code in AUTH_CODES:
    kind = AuthError
  elif code in RATE_LIMIT_CODES:
    kind = RateLimited
  elif code in BAD_REQUEST_CODES:
    kind = BadRequest
  elif code in UNKNOWN_OUTCOME_CODES:
    kind = ApiError
  else:
    kind = STATUS_ERRORS.get(status, ApiError)
  return kind(code, *args, code=code)


def failed_item(data: Any) -> dict[str, Any] | None:
  """The item whose `sCode` tells how a batch failed.

  One that may have been executed goes first, so that the batch is not taken for rejected.
  Otherwise it is the first that failed.
  """
  if isinstance(data, list):
    failed = [x for x in data if isinstance(x, dict) and x.get('sCode', '0') != '0']
    unknown = [x for x in failed if x['sCode'] in UNKNOWN_OUTCOME_CODES]
    return next(iter(unknown + failed), None)


def unwrap(envelope: Envelope, *, status: int = 200) -> Any:
  """Return the `data` of a response, or raise its error.

  Code `2` means that a batch partly succeeded. Its data is returned, since some items were
  executed: each one tells its own result in `sCode`. Code `1` means that every item failed,
  so it raises with the `sCode` of `failed_item` as the error code. Any `data` of an error is
  kept in the exception.

  Args:
    envelope: The response.
    status: HTTP status it came with.

  Raises:
    ApiError: The response is an error.
  """
  code, data = str(envelope['code']), envelope.get('data')
  if code in ('0', '2'):
    return data
  elif code == '1' and (item := failed_item(data)) is not None:
    raise error(item['sCode'], item.get('sMsg', ''), data)
  elif data:
    raise error(code, envelope['msg'], data, status=status)
  else:
    raise error(code, envelope['msg'], status=status)


def unwrap_http(response: httpx.Response) -> Any:
  """Return the `data` of an HTTP response, or its SBE message, or raise its error.

  A route that a site does not serve answers with a web page or a redirect, not JSON. So can a
  proxy in between, which does not prove that OKX refused the request: such an error has no
  `code`, and is not a `BadRequest`.

  Args:
    response: The HTTP response.

  Raises:
    ApiError: The response is an error.
    ValidationError: The response succeeded without the expected envelope, or is not SBE that
      can be read.
  """
  if response.headers.get('content-type', '').startswith('application/sbe'):
    _, message = decode(response.content)
    return message
  status = response.status_code
  try:
    envelope = validate_envelope(response.content)
  except ValidationError:
    if response.is_success:
      raise
    location = response.headers.get('location', '')
    message = f'HTTP {status} without an OKX envelope'
    kind = STATUS_ERRORS.get(status, ApiError)
    raise kind(message, location) from None
  return unwrap(envelope, status=status)
