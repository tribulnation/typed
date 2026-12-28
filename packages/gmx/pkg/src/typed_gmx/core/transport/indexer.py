"""HTTP transport of the history indexer."""

from typing_extensions import Any, Mapping
from dataclasses import dataclass

from typed_core.http import HttpClient

from ..endpoint.indexer import IndexerClient
from ..envelope import json_result
from ..exc import ApiError, BadRequest, ValidationError

REFUSED = ('validation-failed', 'parse-failed')
"""Codes of a query the indexer did not run."""


@dataclass(kw_only=True)
class HttpIndexerClient(IndexerClient):
  """The indexer's GraphQL endpoint."""

  url: str
  chain_id: int
  http: HttpClient
  validate: bool

  async def __aenter__(self):
    await self.http.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    await self.http.__aexit__(exc_type, exc_value, traceback)

  async def query(self, query: str, variables: Mapping[str, Any]) -> dict[str, Any]:
    """Run a GraphQL query and return its `data`.

    Raises:
      BadRequest: The query is invalid.
      ApiError: The query failed. The indexer answers `200` with `errors` in both cases.
    """
    response = await self.http.request(
      'POST', self.url, json={'query': query, 'variables': variables}
    )
    reply = json_result(response)
    errors = reply.get('errors') if isinstance(reply, dict) else None
    if errors:
      text = '; '.join(error['message'] for error in errors)
      code = errors[0].get('extensions', {}).get('code')
      if code in REFUSED:
        raise BadRequest(text, errors, code=code)
      else:
        raise ApiError(text, errors, code=code)
    elif isinstance(reply, dict) and isinstance(reply.get('data'), dict):
      return reply['data']
    else:
      raise ValidationError(f'Expected GraphQL data: {response.text[:200]!r}')
