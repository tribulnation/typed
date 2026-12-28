"""HTTP replies and their mapping onto `typed_core` exceptions.

Success is a bare JSON body. A failure is an HTTP status with the server's own error: the GMX
API's `{message, code?, details?}`, where `message` is a sentence or an object keyed by
parameter, or the oracle API's `{error}` or `{errors}`. A `4XX` with one is a refusal.
Anything else that is no success (a `5XX`, a proxy's page) proves nothing: after a
`submit`, the order may still execute.
"""

from typing_extensions import Any, NoReturn
from decimal import Decimal
import json

import httpx

from .exc import ApiError, AuthError, BadRequest, RateLimited, ValidationError


def raise_status(
  response: httpx.Response,
  *args: Any,
  own: bool,
  code: int | str | None = None,
) -> NoReturn:
  """Raise the exception matching an unsuccessful HTTP status.

  Args:
    response: The unsuccessful response.
    args: The exception's arguments.
    own: Whether the body is the server's own error, not a proxy's.
    code: The server's error code, when it sent one.

  Raises:
    AuthError: Status `401` or `403`.
    RateLimited: Status `429`. Its last argument is the `Retry-After` header.
    BadRequest: Any other `4XX` but `408`, with the server's `own` error.
    ApiError: Anything else. The request may have been executed.
  """
  status = response.status_code
  if status in (401, 403):
    raise AuthError(*args, code=code)
  elif status == 429:
    raise RateLimited(*args, response.headers.get('Retry-After'), code=code)
  elif own and 400 <= status < 500 and status != 408:
    raise BadRequest(*args, code=code)
  else:
    raise ApiError(*args, code=code)


def error_text(message: object) -> str:
  """An error's message as one line: parameter errors read `body.size: invalid string value`."""
  if isinstance(message, dict):
    return '; '.join(
      f'{name}: {problem.get("message") if isinstance(problem, dict) else problem}'
      for name, problem in message.items()
    )
  elif isinstance(message, list):
    return '; '.join(map(str, message))
  else:
    return str(message)


def json_result(response: httpx.Response) -> Any:
  """The JSON body of a successful response, non-integer numbers as `Decimal`. `None` for a
  `204`, which has none.

  An error carries its message, then the whole reply with its HTTP `status` and `traceId`,
  the id GMX asks for in a support request.

  Raises:
    AuthError, RateLimited, BadRequest, ApiError: The status is no success; see
      `raise_status`.
    ValidationError: A successful body is not JSON.
  """
  if response.status_code == 204:
    return None
  try:
    body = json.loads(response.content, parse_float=Decimal)
  except ValueError:
    body = None
    if response.is_success:
      raise ValidationError(f'Expected a JSON body: {response.text[:200]!r}') from None
  if response.is_success:
    return body
  error: dict[str, Any] = body if isinstance(body, dict) else {}
  name = next((name for name in ('message', 'error', 'errors') if name in error), None)
  reply: dict[str, Any] = {
    'status': response.status_code,
    'message': response.text[:200],
  }
  if name is not None:
    reply |= {**error, 'message': error[name]}
  if (trace_id := response.headers.get('X-Trace-Id')) is not None:
    reply['traceId'] = trace_id
  text = f'{error_text(reply["message"])} (HTTP {response.status_code})'
  raise_status(response, text, reply, own=name is not None, code=reply.get('code'))
