"""HTTP transport: signing, sending and unwrapping."""

from typing_extensions import Any, Mapping
from dataclasses import dataclass, field
from urllib.parse import quote
import json
import time

from typed_core.exceptions import AuthError
from typed_core.http import HttpClient

from ..auth import Credentials, sign
from ..endpoint.rpc import Method, RpcMeta
from ..envelope import unwrap
from ..hosts import Hosts

LISTEN_KEY_PATH = '/openApi/user/auth/userDataStream'
DEMO_PATHS = ('/openApi/swap/', LISTEN_KEY_PATH)
"""The calls sent to the demo host."""


def text(value: object) -> str:
  """A parameter as BingX signs and reads it: text as it is, anything else as JSON."""
  if isinstance(value, str):
    return value
  else:
    return json.dumps(value, separators=(',', ':'), ensure_ascii=False)


def query_string(params: Mapping[str, Any]) -> str:
  """Join parameters in their order, encoding their values."""
  return '&'.join(
    f'{name}={quote(text(value), safe="")}' for name, value in params.items()
  )


@dataclass(kw_only=True)
class HttpTransport:
  """Sends requests to BingX."""

  hosts: Hosts
  demo: bool
  """Whether the hosts are those of demo trading, which only has some calls."""
  credentials: Credentials | None
  """`None` allows only public requests."""
  http: HttpClient = field(default_factory=HttpClient)

  async def request(
    self,
    method: Method,
    path: str,
    *,
    params: Mapping[str, Any] = {},
    meta: RpcMeta = {},
  ) -> Any:
    """Send one request and return the `data` of its response.

    Args:
      method: HTTP method.
      path: Request path.
      params: Parameters, as decoded from JSON.
      meta: How to send it, and whether it answers a file.

    Raises:
      AuthError: The request needs credentials and the client has none, or it is private and
        demo trading does not have it.
    """
    has_demo = path.startswith(DEMO_PATHS)
    url = (self.hosts.swap_http if has_demo else self.hosts.http) + path
    headers: dict[str, str] = {}
    # Some public calls need the timestamp too.
    params = dict(sorted({**params, 'timestamp': int(time.time() * 1000)}.items()))
    if not meta.get('public'):
      if self.credentials is None:
        raise AuthError(f'{path} needs credentials, but the client has none.')
      if self.demo and not has_demo:
        raise AuthError(f'{path} is not part of demo trading.')
      headers['X-BX-APIKEY'] = self.credentials.api_key
      signed = {name: text(value) for name, value in params.items()}
      params['signature'] = sign(signed, secret=self.credentials.api_secret)
    if meta.get('json'):
      headers['Content-Type'] = 'application/json'
      if meta.get('signed_in_query'):
        in_query = {name: params.pop(name) for name in ('timestamp', 'signature')}
        url = f'{url}?{query_string(in_query)}'
      response = await self.http.request(
        method, url, content=text(params), headers=headers
      )
    else:
      response = await self.http.request(
        method, f'{url}?{query_string(params)}', headers=headers
      )
    is_json = response.content.startswith(b'{')
    if meta.get('file') and response.is_success and not is_json:
      return response.content
    else:
      return unwrap(response)
