"""BingX's response envelope and the mapping of its error codes to exceptions."""

from typing_extensions import Any
from decimal import Decimal
import json
import re

import httpx

from typed_core.exceptions import (
  ApiError,
  AuthError,
  BadRequest,
  RateLimited,
  ValidationError,
)

AUTH_CODES = frozenset({100001, 100004, 100403, 100412, 100413, 100419})
"""The key, its signature or its permissions were rejected, or the call is only for main
accounts."""

RATE_LIMIT_CODES = frozenset({100410, 109403, 109429})
"""Too many requests, or the same failing request too many times."""

UNKNOWN_OUTCOME_CODES = frozenset(
  {
    100208,
    100466,
    100500,
    100501,
    101208,
    101214,
    101219,
    101412,
    101481,
    101500,
    101505,
    102201,
    102202,
    103200,
    104500,
    106500,
    109201,
    109500,
    109501,
    109702,
    110200,
    110500,
    118500,
  }
)
"""BingX does not say that nothing was executed.

It was busy, timed out or asks to retry, it ran out of liquidity (101208), its matching engine
cancelled the order (102201, 102202), or the `clientOrderId` is repeated (101481, 109201) and
the first order may be open.
"""

BAD_REQUEST_CODES = frozenset(
  {
    80015,
    80016,
    100202,
    100204,
    100400,
    100404,
    100414,
    100421,
    100424,
    100437,
    100440,
    100441,
    100450,
    100453,
    100490,
    101201,
    101202,
    101204,
    101205,
    101206,
    101209,
    101210,
    101211,
    101212,
    101215,
    101222,
    101243,
    101253,
    101290,
    101400,
    101402,
    101413,
    101414,
    101415,
    101419,
    101425,
    101428,
    101429,
    101434,
    101460,
    101461,
    101479,
    101483,
    101484,
    101485,
    101487,
    104103,
    104108,
    104411,
    104414,
    104418,
    104423,
    104424,
    104426,
    104427,
    104435,
    109400,
    109404,
    109415,
    109417,
    109418,
    109419,
    109420,
    109421,
    109425,
    109430,
    110203,
    110206,
    110280,
    110284,
    110287,
    110400,
    110401,
    110402,
    110406,
    110407,
    110411,
    110412,
    110413,
    110414,
    110415,
    110416,
    110418,
    110419,
    110420,
    110422,
    110424,
    110425,
    110426,
    110427,
    110428,
    112414,
    112605,
    118420,
    124402,
    124405,
  }
)
"""BingX refused the request: it is malformed, names something that does not exist, or the
account or the market does not allow it, such as when the margin is not enough."""


UNKNOWN_OUTCOME_TEXTS = {
  100400: ('busy', 'internetconnection'),
  101400: ('clientorderid',),
  109400: ('busy', 'internetconnection'),
}
"""Codes of a refusal that BingX also uses when it is busy, or when the `clientOrderId` is repeated
and the first order may be open. The letters of the message tell which."""


def error(code: int, message: object, *args: object, status: int = 200) -> ApiError:
  """Build the exception for an error code.

  Args:
    code: BingX's error code, kept as the exception's `code`.
    message: BingX's message.
    args: More context to show in the exception.
    status: HTTP status. It is also the `code` of a response without one.

  References:
    - [Error codes](https://developers.bingx.com/api-docs/en?view=docs&id=error-codes)
  """
  letters = re.sub('[^a-z]', '', str(message).lower())
  unknown = any(text in letters for text in UNKNOWN_OUTCOME_TEXTS.get(code, ()))
  args = (message, *args)
  if code in UNKNOWN_OUTCOME_CODES or unknown:
    return ApiError(code, *args, code=code)
  elif code in AUTH_CODES or status == 401:
    return AuthError(code, *args, code=code)
  elif code in RATE_LIMIT_CODES or status in (403, 418, 429):
    # BingX answers 403 to a client it blocks for sending too much.
    return RateLimited(code, *args, code=code)
  elif code in BAD_REQUEST_CODES:
    return BadRequest(code, *args, code=code)
  else:
    return ApiError(code, *args, code=code)


def decode(text: str | bytes) -> Any:
  """Decode JSON, keeping every digit of its decimal numbers."""
  return json.loads(text, parse_float=Decimal)


def unwrap(response: httpx.Response) -> Any:
  """Return the `data` of a response, or raise its error.

  A few calls answer without the envelope, or put their fields next to `code`. Those
  return the whole body, or `None` if it is empty.

  Raises:
    ApiError: The response is an error. BingX sends most of them with HTTP status 200. If a
      batch of orders partly failed, `args[2]` is the whole reply, with the orders that were
      placed in `['data']['orders']`.
    ValidationError: The response succeeded, but is not JSON.
  """
  status = response.status_code
  if status == 204:
    # The listen key calls answer this when the key is missing.
    raise BadRequest(status, 'BingX received no parameters')
  if response.is_success and not response.content:
    return None
  try:
    body = decode(response.content)
  except ValueError as e:
    if response.is_success:
      raise ValidationError('BingX sent something that is not JSON') from e
    raise error(status, response.text[:200], status=status) from None
  if isinstance(body, dict) and (code := body.get('code', 0)) != 0:
    data = body.get('data')
    if isinstance(data, dict) and data.get('orders'):
      # A batch that partly failed: these orders are live.
      raise ApiError(code, body.get('msg', ''), body, code=code)
    raise error(code, body.get('msg', ''), status=status)
  if not response.is_success:
    raise error(status, body, status=status)
  return body['data'] if isinstance(body, dict) and 'data' in body else body
