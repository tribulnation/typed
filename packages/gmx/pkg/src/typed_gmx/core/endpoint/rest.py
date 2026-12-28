"""Base endpoint class of the HTTP APIs: the GMX API and the oracle API."""

from typing_extensions import (
  Any,
  Literal,
  Mapping,
  NotRequired,
  Protocol,
  Sequence,
  TypedDict,
  TypeVar,
)
from types import UnionType

from ..wire import dump_request, encode_query, fill_path, json_body
from .base import Client, Endpoint

T = TypeVar('T', default=Any)

Method = Literal['GET', 'POST']


class Meta(TypedDict):
  """Facts of one HTTP call; `{}` for most."""

  verbatim: NotRequired[Sequence[str]]
  """Body fields sent exactly as given. Everywhere else in a body, integers go as strings."""


class RestClient(Client, Protocol):
  """What an HTTP API's transport implements."""

  async def request(
    self,
    method: Method,
    path: str,
    *,
    body: bytes | None = None,
  ) -> Any:
    """Send one request, map errors and return the decoded reply.

    Args:
      method: HTTP verb.
      path: Path and query string.
      body: JSON body.
    """
    ...


class RestEndpoint(Endpoint[RestClient]):
  """Base class of HTTP endpoints."""

  async def request(
    self,
    request: Mapping[str, Any] | None = None,
    *,
    method: Method,
    path: str,
    meta: Meta,
    validate: bool | None = None,
    request_type: type[Any] | UnionType | None = None,
    response_type: type[T] | UnionType | None = None,
  ) -> T:
    """Perform one call: `request` fills `path`'s placeholders, and the rest of it goes in
    the query string (`GET`) or the JSON body (`POST`)."""
    values = dump_request(request, request_type)
    path = fill_path(path, values)
    body = None
    if method == 'POST':
      body = json_body(values, verbatim=meta.get('verbatim', ()))
    elif values:
      path += '?' + encode_query(values)
    reply = await self.client.request(method, path, body=body)
    return self.validated(reply, response_type, validate)
