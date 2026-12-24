"""Pacifica's response envelopes, REST and WebSocket, and their mapping onto `typed_core`
exceptions.

REST: `{success, data, error, code, error_id}`, some with more fields beside `data`
(`next_cursor` and `has_more` on a page, `last_order_id` on a snapshot). WebSocket:
`{code, data, id, type, t, rl}`, or `{code, err, t}` on failure.
"""

from typing_extensions import Any, NoReturn
from decimal import Decimal
import json

import httpx

from .exc import ApiError, AuthError, BadRequest, RateLimited, ValidationError

SIGNATURE_ERRORS = frozenset(
  {
    'signature_malformed',
    'signature_expired',
    'signature_verification_failed',
    'signed_message_invalid',
    'signer_invalid',
    'eip712_signature_malformed',
    'eip712_message_invalid',
    'eip712_verification_failed',
  }
)
"""`error_id`s of a rejected signature, sent with status `400`."""
SERVER_CODES = frozenset({0, 14, 26, 27})
"""Codes after which the operation may have run: `INTERNAL` (TWAP calls also send it
for plain rejections), `DATABASE_ERROR`, `CHANNEL_CLOSED` and `RESPONSE_DROPPED`.
"""
REFUSALS = frozenset(
  {
    'account_not_found',
    'immediate_liquidation',
    'insufficient_balance',
    'invalid_amount',
    'no_position_for_reduce_only_order',
    'no_reasonable_price',
    'permanent_validation_failure',
  }
)
"""`error_id`s that prove nothing ran, though they come with REST code `0` or WebSocket
code `420`, which also cover unknown outcomes.
"""


def raise_rest_error(status: int, payload: Any) -> NoReturn:
  """Raise the exception for a failed REST call. Its `code` is Pacifica's business
  code, or its `error_id` when there is none or it only says `0`.

  Raises:
    AuthError: Status `401`/`403`, or a rejected signature.
    RateLimited: Status `429`.
    ApiError: Status `5xx` or `408`, one of `SERVER_CODES`, or no code of Pacifica's, as
      when a proxy answers. The operation may have run.
    BadRequest: Any other code: Pacifica refused it.
  """
  # Pacifica sends both; a gateway's own JSON can have a `code` that means something else.
  own = isinstance(payload, dict) and payload.keys() >= {'code', 'error_id'}
  code, error_id = (payload['code'], payload['error_id']) if own else (None, None)
  if code in (None, status) or (code == 0 and error_id in REFUSALS):
    code = error_id
  if status in (401, 403) or code in SIGNATURE_ERRORS:
    raise AuthError(status, payload, code=code)
  elif status == 429:
    raise RateLimited(status, payload, code=code)
  elif status >= 500 or status == 408 or code is None or code in SERVER_CODES:
    raise ApiError(status, payload, code=code)
  else:
    raise BadRequest(status, payload, code=code)


def unwrap(response: httpx.Response, *, frame: bool = False) -> Any:
  """The result of a REST call: the envelope's `data`, or the whole body of the calls
  that answer without an envelope.

  Args:
    response: The HTTP response.
    frame: Return the whole envelope, for a call with fields beside `data`.

  Raises:
    ApiError: The call failed (see `raise_rest_error`).
    ValidationError: A successful body is not JSON.
  """
  try:
    payload = json.loads(response.text, parse_float=Decimal)
  except ValueError:
    if response.is_success:
      raise ValidationError(f'Response is not JSON: {response.text[:200]!r}') from None
    raise_rest_error(response.status_code, response.text)
  envelope = payload if isinstance(payload, dict) else {}
  if not response.is_success or envelope.get('success') is False:
    raise_rest_error(response.status_code, payload)
  return payload if frame else envelope.get('data', payload)


def raise_ws_error(reply: Any) -> NoReturn:
  """Raise the exception for a failed WebSocket request, from its `code`.

  Raises:
    AuthError: `401` invalid signature, `402` invalid signer, `403` unauthorized.
    RateLimited: `429`.
    ApiError: `420` (engine error) without a reason that proves a refusal, or `500` and
      above. The operation may have run.
    BadRequest: Anything else, such as `400` (invalid).
  """
  code, error_id = reply['code'], reply.get('error_id')
  if error_id in REFUSALS:
    raise BadRequest(reply.get('err'), reply, code=error_id)
  elif code in (401, 402, 403):
    raise AuthError(reply.get('err'), reply, code=code)
  elif code == 429:
    raise RateLimited(reply.get('err'), reply, code=code)
  elif code == 420 or code >= 500:
    raise ApiError(reply.get('err'), reply, code=code)
  else:
    raise BadRequest(reply.get('err'), reply, code=code)
