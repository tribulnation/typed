"""Contract calls through the user's own JSON-RPC node."""

from typing_extensions import Any, Mapping
from dataclasses import dataclass

from ..abi import decode_result, encode_call, encode_params
from ..endpoint.contract import TOKEN, ContractClient
from ..exc import LogicError, ValidationError
from ..node import Node


@dataclass(kw_only=True)
class NodeContractClient(ContractClient):
  """GMX's contracts on one chain."""

  node: Node
  contracts: Mapping[str, str]
  """The chain's address table."""
  validate: bool

  async def __aenter__(self):
    await self.node.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    await self.node.__aexit__(exc_type, exc_value, traceback)

  def transaction(
    self,
    function: str,
    values: Mapping[str, Any],
    *,
    contract: str,
    inputs: str,
    value: int = 0,
  ) -> dict[str, Any]:
    """The call as an unsigned transaction.

    Raises:
      LogicError: The contract is not deployed on this chain.
      BadRequest: A value does not fit its ABI type.
    """
    if contract == TOKEN:
      encode_params('address token', values)  # refuses one that is no address
      to = values['token']
    elif (to := self.contracts.get(contract)) is None:
      raise LogicError(f'GMX has no {contract} on this chain')
    filled = {
      'dataStore': self.contracts['DataStore'],
      'referralStorage': self.contracts['ReferralStorage'],
      'spender': self.contracts['Router'],
    }
    data = encode_call(function, inputs, {**filled, **values})
    return {'to': to, 'data': data, 'value': value}

  async def read(
    self,
    function: str,
    values: Mapping[str, Any],
    *,
    contract: str,
    inputs: str,
    outputs: str,
  ) -> Any:
    """Call the function at the latest block; see `eth_call` for its errors."""
    call = self.transaction(function, values, contract=contract, inputs=inputs)
    return decode_result(outputs, await self.eth_call(call['to'], call['data']))

  async def eth_call(self, to: str, data: str) -> bytes:
    """Call a contract at the latest block, without sending a transaction.

    Raises:
      As `Node.call`; `ValidationError` too when the reply holds no bytes.
    """
    result = await self.node.call('eth_call', {'to': to, 'data': data}, 'latest')
    if isinstance(result, str) and result.startswith('0x'):
      return bytes.fromhex(result[2:])
    else:
      raise ValidationError('The node answered eth_call with no bytes')
