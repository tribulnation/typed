"""Base endpoint class of GMX's contract functions."""

from typing_extensions import Any, Mapping, NotRequired, Protocol, TypedDict, TypeVar
from types import UnionType

from ..exc import ApiError
from ..wire import dump_request
from .base import Client, Endpoint

T = TypeVar('T', default=Any)

SIMULATED = 'EndOfOracleSimulation'
"""The error that a simulation ends with when the request would have executed."""

TOKEN = 'Token'
"""The `contract` of a function of any token: the request's `token` is its address."""


class Meta(TypedDict):
  """The function's contract and signature. Its name is the endpoint's `path`."""

  contract: str
  """The contract's name in the chain's address table: `Reader`. Or `TOKEN`."""
  inputs: str
  """The function's parameters as in Solidity: `address dataStore, uint256 start`. The
  client fills `dataStore`, `referralStorage` and `spender`, which is GMX's `Router`, so no
  request declares them."""
  outputs: NotRequired[str]
  """What it returns, written the same way and naming each value when there are several.
  Absent when the function writes: the endpoint then returns a transaction to send."""
  payable: NotRequired[str]
  """The request field with the native token to send, which is not one of `inputs`."""
  simulation: NotRequired[bool]
  """The function only simulates: it always reverts, with `EndOfOracleSimulation` when all
  went well. The endpoint then returns nothing, and raises any other error."""


class ContractClient(Client, Protocol):
  """What the contracts' transport implements."""

  async def read(
    self,
    function: str,
    values: Mapping[str, Any],
    *,
    contract: str,
    inputs: str,
    outputs: str,
  ) -> Any:
    """Call a function and return what it answers, by name."""
    ...

  def transaction(
    self,
    function: str,
    values: Mapping[str, Any],
    *,
    contract: str,
    inputs: str,
    value: int = 0,
  ) -> dict[str, Any]:
    """The unsigned transaction `{to, data, value}` that calls a function."""
    ...


class ContractEndpoint(Endpoint[ContractClient]):
  """Base class of contract functions."""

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
    """Read through the node, or build the transaction of a function that writes.

    Building one sends nothing and needs no node.
    """
    values = dump_request(request, request_type)
    contract, inputs = meta['contract'], meta['inputs']
    if 'outputs' in meta:
      result: Any = await self.client.read(
        path, values, contract=contract, inputs=inputs, outputs=meta['outputs']
      )
    elif meta.get('simulation'):
      result = None
      try:
        await self.client.read(
          path, values, contract=contract, inputs=inputs, outputs=''
        )
      except ApiError as error:
        if error.code != SIMULATED:
          raise
      else:
        raise ApiError(f'{path} did not simulate anything')
    else:
      value = values.pop(meta['payable'], 0) if 'payable' in meta else 0
      result = self.client.transaction(
        path, values, contract=contract, inputs=inputs, value=value
      )
    return self.validated(result, response_type, validate)
