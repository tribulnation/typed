"""Calls to the user's own Solana node."""

from typing_extensions import Any, Mapping
from contextvars import ContextVar
from dataclasses import dataclass, field
import logging

import httpx

from typed_core.http import HttpClient

from .envelope import retry_after
from .exc import (
  ApiError,
  AuthError,
  BadRequest,
  LogicError,
  NetworkError,
  RateLimited,
  ValidationError,
)
from .program_errors import transaction_error

calling: ContextVar[bool] = ContextVar('calling', default=False)
"""Whether a call to a node is being made."""


def hide_url(record: logging.LogRecord) -> bool:
  """Leave the URL of a node out of the line `httpx` logs for every request."""
  if calling.get() and isinstance(record.args, tuple):
    record.args = tuple(
      '<rpc_url>' if isinstance(arg, httpx.URL) else arg for arg in record.args
    )
  return True


logging.getLogger('httpx').addFilter(hide_url)


@dataclass(kw_only=True)
class Node:
  """One JSON-RPC node."""

  url: str | None = field(default=None, repr=False)
  """Often carries a key."""
  http: HttpClient = field(default_factory=HttpClient)

  async def call(self, method: str, *params: Any) -> Any:
    """Call the node and return the `result`.

    Raises:
      LogicError: There is no URL, or it is not a valid one.
      AuthError, RateLimited, BadRequest: The node refused the HTTP request. A
        `RateLimited` ends its `args` with the seconds to wait, or `None`.
      ApiError: The node answered with an error. When it is a transaction that would fail,
        `code` is the name of the program's error, such as `MarginInsufficient`.
      NetworkError: The node could not be reached, or answered with a 5xx status.
      ValidationError: The reply is not a JSON-RPC response.
    """
    if self.url is None:
      raise LogicError('This needs a Solana node: build the client with `rpc_url`')
    call = {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}
    # The URL often carries a key: logs, errors and tracebacks leave it out, and quote only
    # a JSON-RPC error, since other replies often repeat the path.
    token = calling.set(True)
    try:
      if (httpx.URL(self.url).port or 0) > 65535:
        raise httpx.InvalidURL('port out of range')
      response = await self.http.request('POST', self.url, json=call)
    except httpx.InvalidURL:
      raise LogicError('`rpc_url` is not a valid URL') from None
    except NetworkError as error:
      raise NetworkError(
        f'Could not reach the node for {method}', sent=error.sent
      ) from error.__cause__
    finally:
      calling.reset(token)
    status = response.status_code
    if response.is_server_error:
      raise NetworkError(f'The node answered {status}')
    try:
      reply = response.json()
    except ValueError:
      reply = None
    error = reply.get('error') if isinstance(reply, dict) else None
    if status in (401, 403):
      raise AuthError(method, status, error, code=status)
    elif status == 429:
      raise RateLimited(method, status, error, retry_after(response), code=status)
    elif not response.is_success:
      raise BadRequest(method, status, error, code=status)
    elif isinstance(error, dict):
      raise node_error(method, error)
    elif isinstance(reply, dict) and 'result' in reply:
      return reply['result']
    else:
      raise ValidationError(f'The node answered {method} with no JSON-RPC response')


def node_error(method: str, error: Mapping[str, Any]) -> ApiError:
  """The exception for a JSON-RPC error."""
  data = error.get('data')
  if isinstance(data, dict) and data.get('err') is not None:
    failure = transaction_error(data['err'], data.get('logs') or [])
    return ApiError(f'{method}: {failure}', code=failure.code)
  else:
    return ApiError(method, error, code=error.get('code'))
