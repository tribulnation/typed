"""Base endpoint class of the history indexer: GraphQL queries built from an endpoint's own
types."""

from typing_extensions import (
  Any,
  Literal,
  Mapping,
  NotRequired,
  Protocol,
  TypedDict,
  TypeVar,
  get_args,
  get_type_hints,
  is_typeddict,
)
from functools import cache
from types import UnionType

from ..wire import dump_request
from .base import Client, Endpoint

T = TypeVar('T', default=Any)


class Meta(TypedDict):
  """How an indexer call is built."""

  kind: Literal['raw', 'table', 'resolver']
  """`raw` sends the caller's own query; `table` reads rows of the table that `path` names;
  `resolver` calls the calculated query that it names."""
  arguments: NotRequired[Mapping[str, str]]
  """The GraphQL type of each argument a resolver takes, `chainId` left out."""


class IndexerClient(Client, Protocol):
  """What the indexer's transport implements."""

  chain_id: int
  """The client's chain."""

  async def query(self, query: str, variables: Mapping[str, Any]) -> dict[str, Any]:
    """Run a GraphQL query and return its `data`."""
    ...


@cache
def selection(type_: Any) -> str:
  """The GraphQL selection of every field a response type declares; empty for a scalar.

  A list or an optional value selects what it holds.
  """
  if is_typeddict(type_):
    fields = get_type_hints(type_).items()
    return '{ ' + ' '.join(name + selection(hint) for name, hint in fields) + ' }'
  else:
    return next(filter(None, map(selection, get_args(type_))), '')


class IndexerEndpoint(Endpoint[IndexerClient]):
  """Base class of indexer endpoints."""

  async def request(
    self,
    request: Mapping[str, Any] | None = None,
    *,
    path: str,
    meta: Meta,
    validate: bool | None = None,
    request_type: type[Any] | UnionType | None = None,
    response_type: type[T] | UnionType | None = None,
  ) -> T:
    """Query the table or resolver that `path` names, on the client's chain only, selecting
    the fields of `response_type`. A `raw` query is sent as it is, for every chain that the
    indexer serves."""
    values = dump_request(request, request_type)
    if meta['kind'] == 'raw':
      result: Any = await self.client.query(
        values['query'], values.get('variables', {})
      )
    else:
      if meta['kind'] == 'table':
        types: Mapping[str, str] = {
          'where': f'{path}_bool_exp!',
          'order_by': f'[{path}_order_by!]',
          'limit': 'Int',
          'offset': 'Int',
        }
        # Always the outer `_and`, so that no `where` can widen it to another chain.
        on_chain = {'chainId': {'_eq': self.client.chain_id}}
        values['where'] = {'_and': [on_chain, values.get('where', {})]}
      else:
        types = {**meta.get('arguments', {}), 'chainId': 'Int'}
        values['chainId'] = self.client.chain_id
      declared = ', '.join(f'${name}: {types[name]}' for name in values)
      passed = ', '.join(f'{name}: ${name}' for name in values)
      query = f'query({declared}) {{ {path}({passed}) {selection(response_type)} }}'
      result = (await self.client.query(query, values)).get(path)
    return self.validated(result, response_type, validate)
