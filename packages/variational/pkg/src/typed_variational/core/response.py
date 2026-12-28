"""Reading a reply: its JSON body, or the exception for the error it reports."""

from typing_extensions import Any, NoReturn
from decimal import Decimal
import json

import httpx

from .exc import ApiError, AuthError, BadRequest, RateLimited, ValidationError


def raise_error(status: int, payload: Any) -> NoReturn:
  """Raise the exception for a failed request. Its `code` is Variational's `error_code`.

  Raises:
    AuthError: The API key, its signature or its scope was refused.
    RateLimited: Too many requests.
    BadRequest: Variational refused the request: nothing was done.
    ApiError: Anything else. An order or a cancellation may have gone through, unless
      `code` says otherwise.
  """
  code = payload.get('error_code') if isinstance(payload, dict) else None
  if status == 429:
    raise RateLimited(status, payload, code=code)
  elif status == 401 or code == 'insufficient_scope':
    raise AuthError(status, payload, code=code)
  # Variational saw this very request before, and says nothing of how that one ended.
  elif status < 500 and code is not None and code != 'replayed_request':
    raise BadRequest(status, payload, code=code)
  else:
    raise ApiError(status, payload, code=code)


def read_response(response: httpx.Response) -> Any:
  """The JSON body of a successful reply.

  Raises:
    ApiError: The request failed (see `raise_error`).
    ValidationError: A successful reply is not JSON.
  """
  try:
    payload = json.loads(response.text, parse_float=Decimal)
  except ValueError:
    if response.is_success:
      raise ValidationError(f'Response is not JSON: {response.text[:200]!r}') from None
    payload = response.text
  if response.is_success:
    return payload
  else:
    raise_error(response.status_code, payload)
