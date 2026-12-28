"""Calls to the user's own JSON-RPC node."""

from typing_extensions import Any
from dataclasses import dataclass, field
import re

import httpx

from typed_core.http import HttpClient

from .contract_errors import revert_reason
from .envelope import raise_status
from .exc import ApiError, LogicError, NetworkError, ValidationError


def parse_quantity(value: object) -> int:
  """Parse a number from a node, which sends it as `0x`-prefixed hex."""
  if isinstance(value, str) and re.fullmatch('0x[0-9a-fA-F]+', value):
    return int(value, 16)
  else:
    raise ValidationError('The node answered with no number')


@dataclass(kw_only=True)
class Node:
  """One JSON-RPC node."""

  url: str | None = field(repr=False)
  """Often carries a key: errors leave it out."""
  http: HttpClient

  async def __aenter__(self):
    await self.http.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    await self.http.__aexit__(exc_type, exc_value, traceback)

  async def call(self, method: str, *params: Any) -> Any:
    """Call the node and return the `result`.

    Raises:
      LogicError: There is no URL, or it is not a valid one.
      AuthError, RateLimited: The node refused the HTTP request.
      ApiError: The contract refused the call: `code` is the name of its error, such as
        `EmptyMarket`. Or the node answered with an error of its own. The second argument is
        the node's JSON-RPC error. It is `None` when the reply held none, and after a 408 or
        a 5XX: the node may still have done what was asked.
      NetworkError: The node could not be reached.
      ValidationError: The reply is not a JSON-RPC response.
    """
    if self.url is None:
      raise LogicError('This needs a node: build the client with `rpc_url`')
    request = {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}
    try:
      if (httpx.URL(self.url).port or 0) > 65535:
        raise httpx.InvalidURL('port out of range')
      response = await self.http.request('POST', self.url, json=request)
    except httpx.InvalidURL:
      raise LogicError('`rpc_url` is not a valid URL') from None
    except NetworkError as error:
      raise NetworkError('Could not reach the node', sent=error.sent) from (
        error.__cause__
      )
    try:
      reply = response.json()
    except ValueError:
      reply = None
    error = reply.get('error') if isinstance(reply, dict) else None
    answer = None
    # Only a JSON-RPC error has a code. Any other may be a proxy's, which may repeat the URL.
    if isinstance(error, dict) and 'code' in error:
      if not response.is_server_error and response.status_code != 408:
        answer = error
      reason = revert_reason(error.get('data'))
      if reason is not None:
        name, text = reason
        raise ApiError(f'{method}: {text}', answer, code=name)
      elif response.is_success:
        raise ApiError(f'{method}: {error.get("message")}', answer, code=error['code'])
    if not response.is_success:
      raise_status(response, 'The node answered with an error', answer, own=False)
    if isinstance(reply, dict) and 'result' in reply:
      return reply['result']
    else:
      raise ValidationError(f'The node answered {method} with no JSON-RPC response')
