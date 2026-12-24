"""REST transport: authentication, signing, the envelope and validation, over one host."""

from typing_extensions import Any, TypeVar
from dataclasses import dataclass
from functools import cached_property

from typed_core.http import HttpClient
from typed_core.validation import validator

from ..auth import Credentials, signed_text
from ..context import SigningContext
from ..endpoint.rpc import Meta, Method, RpcClient
from ..envelope import unwrap
from ..exc import AuthError
from ..signing import PREPARERS
from ..types import timestamp_millis

T = TypeVar('T')


def query_value(value: Any) -> str:
  """One query parameter as text: lists comma-separated, booleans in lower case."""
  if isinstance(value, list):
    return ','.join(map(query_value, value))
  else:
    return signed_text(value)


@dataclass(kw_only=True)
class HttpRpcClient(RpcClient):
  """REST client for one edgeX host."""

  base_url: str
  """Scheme and host; paths are complete."""
  http: HttpClient
  """Connection pool, shared by both hosts and owned by the root client."""
  credentials: Credentials | None
  """`None` means only public calls can be made."""
  validate: bool = True
  """Validate responses by default."""

  @cached_property
  def signing(self) -> SigningContext:
    """What signing reads from the venue."""
    return SigningContext(client=self)

  def require_credentials(self) -> Credentials:
    """The credentials, for a private call.

    Raises:
      AuthError: The client was built with `public=True`.
    """
    if self.credentials is None:
      raise AuthError(
        'This call is private: build the client with credentials, not `public=True`.'
      )
    return self.credentials

  async def request(
    self,
    method: Method,
    path: str,
    values: dict[str, Any],
    *,
    meta: Meta,
    validator: validator[T] | None = None,
    validate: bool | None = None,
  ) -> T:
    """Send one request, unwrap the envelope and map errors, then validate.

    Args:
      method: HTTP verb.
      path: Full URL path.
      values: The request's fields: the query string of a `GET`, the JSON body of a `POST`.
      meta: How the call authenticates and signs.
      validator: Response validator.
      validate: Per-call override of response validation.

    Raises:
      AuthError: The call needs a key this client does not have, or edgeX rejected it.
    """
    credentials = self.require_credentials() if 'auth' in meta else None
    if credentials is not None:
      if meta.get('auth') == 'account':
        values = {'accountId': credentials.account_id, **values}
      if (sign := meta.get('sign')) is not None:
        values = await PREPARERS[sign](values, credentials, self.signing)
    if method == 'GET':
      values = {key: query_value(values[key]) for key in sorted(values)}
    headers = (
      credentials.headers(
        method=method,
        path=path,
        body=signed_text(values),
        timestamp=timestamp_millis.now(),
      )
      if credentials is not None
      else None
    )
    response = await self.http.request(
      method,
      self.base_url + path,
      params=values if method == 'GET' else None,
      json=values if method == 'POST' else None,
      headers=headers,
    )
    data = unwrap(response)
    if validator is not None and (self.validate if validate is None else validate):
      return validator.python(data)
    return data
