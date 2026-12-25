"""Calls to the user's own JSON-RPC node."""

from typing_extensions import Any
from dataclasses import dataclass, field
import re

import httpx

from typed_core.http import HttpClient

from .abi import error_name
from .envelope import raise_status, retry_after
from .exc import ApiError, LogicError, NetworkError, ValidationError


def parse_quantity(value: object) -> int:
  """Parse a number from a node, which sends it as `0x`-prefixed hex."""
  if isinstance(value, str) and re.fullmatch('0x[0-9a-fA-F]+', value):
    return int(value, 16)
  else:
    raise ValidationError('The node answered with no number')


def parse_bytes(value: object) -> bytes:
  """Parse bytes from a node, which sends them as `0x`-prefixed hex."""
  if isinstance(value, str) and re.fullmatch('0x([0-9a-fA-F]{2})*', value):
    return bytes.fromhex(value[2:])
  else:
    raise ValidationError('The node answered with no bytes')


@dataclass(kw_only=True)
class Node:
  """One JSON-RPC node."""

  url: str | None = field(default=None, repr=False)
  """Often carries a key."""
  http: HttpClient = field(default_factory=HttpClient)

  async def __aenter__(self):
    await self.http.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    await self.http.__aexit__(exc_type, exc_value, traceback)

  async def call(self, method: str, *params: Any) -> Any:
    """Call the node and return the `result`.

    Raises:
      LogicError: There is no URL, or it is not a valid one.
      AuthError, RateLimited, BadRequest: The node refused the HTTP request.
      ApiError: The node answered with an error. When gTrade's contract refused the call,
        `code` is the name of its error, such as `DelegateNotApproved`.
      NetworkError: The node could not be reached, or answered with a 5xx status.
      ValidationError: The reply is not a JSON-RPC response.
    """
    if self.url is None:
      raise LogicError('This needs a node: build the client with `rpc_url`')
    call = {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}
    # The URL often carries a key: errors and tracebacks leave it out, and quote only a
    # JSON-RPC error, since other replies often repeat the path.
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
    status = response.status_code
    if response.is_server_error:
      raise NetworkError(f'The node answered {status}')
    try:
      reply = response.json()
    except ValueError:
      reply = None
    error = reply.get('error') if isinstance(reply, dict) else None
    code = error.get('code') if isinstance(error, dict) else None
    details = error if code is not None else None
    if not response.is_success:
      raise_status(
        status,
        status,
        details,
        own=False,  # a node's 4XX does not prove that it refused the transaction
        code=code,
        retry_after=retry_after(response),
      )
    if error is not None:
      reason = error_name(error.get('data')) if isinstance(error, dict) else None
      if reason is None:
        raise ApiError(method, details, code=code)
      else:
        raise ApiError(f'{method}: {reason}', details, code=reason)
    if isinstance(reply, dict) and 'result' in reply:
      return reply['result']
    raise ValidationError(f'The node answered {method} with no JSON-RPC response')
