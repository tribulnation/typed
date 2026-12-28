"""Signing and sending transactions to GMX's contracts, through the user's own RPC node."""

from typing_extensions import TYPE_CHECKING, TypeVar
from dataclasses import dataclass, field
import asyncio

from eth_account.signers.local import LocalAccount
from eth_utils.address import to_checksum_address

from typed_core.validation import TypedDict, validator

from .abi import encode_call
from .chains import Deployment
from .exc import ApiError, AuthError, LogicError, NetworkError, ValidationError
from .node import Node, parse_quantity

if TYPE_CHECKING:
  from typed_gmx.schemas import Transaction

ROUTERS = ('ExchangeRouter', 'OrderChangeRouter', 'GlvRouter', 'SubaccountRouter')
"""The contracts that `contracts` builds transactions for, besides tokens."""


@dataclass(frozen=True, kw_only=True)
class SignedTransaction:
  """A signed transaction. Sending it twice cannot execute it twice."""

  raw: str
  """The signed bytes, `0x`-prefixed hex."""
  hash: str
  """Its transaction hash, known before it is sent."""


class NodeTransaction(TypedDict):
  """A transaction as a node holds it. The node sends more fields than these."""

  hash: str
  """The transaction hash."""
  blockNumber: str | None
  """The block it was mined in, in hex; `None` until then. It may have reverted there."""


class Log(TypedDict):
  """An event, as a node sends it."""

  address: str
  topics: list[str]
  data: str
  blockNumber: str
  transactionHash: str


class Receipt(TypedDict):
  """What a mined transaction did, as a node sends it."""

  status: str
  """`0x1`, or `0x0` when it reverted: then it did nothing."""
  blockNumber: str
  transactionHash: str
  logs: list[Log]


T = TypeVar('T', NodeTransaction, Receipt)


def parse_reply(shape: type[T], reply: object) -> T:
  """`reply` as `shape`. The error does not quote it: it may repeat the node's URL."""
  try:
    return validator(shape).python(reply)
  except ValidationError:
    raise ValidationError(f'The node answered with no {shape.__name__}') from None


@dataclass(kw_only=True)
class Transactions:
  """Signs calls to GMX's contracts with the client's wallet and sends them."""

  account: LocalAccount | None = field(default=None, repr=False)
  deployment: Deployment
  """The chain's id and contracts: `sign` signs calls to no others."""
  node: Node
  """A node of the client's chain."""

  async def sign(
    self,
    transaction: 'Transaction',
    *,
    nonce: int | None = None,
    max_fee_per_gas: int | None = None,
  ) -> SignedTransaction:
    """Sign a transaction with the client's wallet, without sending it.

    Only a call to one of GMX's routers on the client's chain, or a token's approval of GMX's
    `Router`, is signed. What the call does is not checked: `data` and `value` are signed as
    they are.

    The node runs it first, at the gas price it would pay, and one that would fail is not
    signed. So wait for an approval's `receipt` before you sign the order that needs it. A
    `gasLimit` is not used: the gas is the node's estimate and a quarter more.

    Without a `nonce`, send each transaction before signing the next one: until then the node
    gives both the same nonce, and only one could execute. Even then the node may not count it
    yet: in quick succession, pass `nonce` and count it yourself.

    Args:
      transaction: What `contracts` built, or the `payload` of a `classic` order that
        `api.orders.txns` prepared.
      nonce: The wallet's next transaction number. Read from the node by default.
      max_fee_per_gas: The highest gas price to accept, in wei: the wallet must hold enough
        to pay it, but is charged the block's own price. By default, twice the latest
        block's.

    Raises:
      AuthError: The client is public.
      LogicError: The transaction is for something else; or the client has no valid
        `rpc_url`.
      ApiError: The node refused a read, or the transaction would fail: then `code` is the
        contract's error, such as `InsufficientExecutionFee`, if the node tells it.
      NetworkError: The node could not be reached.
      ValidationError: The node answered with something else.
    """
    if self.account is None:
      raise AuthError('A public client has no wallet: build it with `private_key`')
    contracts = self.deployment.contracts
    routers = {contracts[name].lower() for name in ROUTERS if name in contracts}
    data, value = transaction['data'], int(transaction['value'])
    if transaction['to'].lower() not in routers:
      approval = encode_call(
        'approve',
        'address spender, uint256 amount',
        {'spender': contracts['Router'], 'amount': 0},
      )
      if len(data) != len(approval) or data.lower()[:-64] != approval[:-64]:
        raise LogicError(
          'The transaction is neither to a router of GMX on this chain nor an approval of '
          f'its `Router`, but to {transaction["to"]}'
        )
      elif value != 0:
        raise LogicError(f'The approval sends {value} wei')
    address, tip = self.account.address, self.deployment.priority_fee
    to = to_checksum_address(transaction['to'])

    async def gas_and_price() -> tuple[int, int]:
      """The gas limit, and the highest gas price to accept."""
      if max_fee_per_gas is None:
        block = await self.node.call('eth_getBlockByNumber', 'latest', False)
        fee = block.get('baseFeePerGas') if isinstance(block, dict) else None
        price = 2 * parse_quantity(fee) + tip
      else:
        price = max_fee_per_gas
      # Without a gas price the node runs it at 0, where GMX takes any execution fee: its
      # lowest is in proportion. With these two it is the block's own, as when it is mined.
      call = {
        'from': address,
        'to': to,
        'data': data,
        'value': hex(value),
        'maxFeePerGas': hex(price),
        'maxPriorityFeePerGas': hex(tip),
      }
      # The price of posting the data can rise before it is mined. Unused gas costs nothing.
      gas = parse_quantity(await self.node.call('eth_estimateGas', call)) * 5 // 4
      return gas, price

    async def next_nonce() -> int:
      """The wallet's next transaction number."""
      if nonce is None:
        return await self.nonce()
      else:
        return nonce

    (gas, price), number = await asyncio.gather(gas_and_price(), next_nonce())
    signed = self.account.sign_transaction(
      {
        'type': 2,
        'chainId': self.deployment.chain_id,
        'nonce': number,
        'to': to,
        'data': bytes.fromhex(data.removeprefix('0x')),
        'value': value,
        'gas': gas,
        'maxPriorityFeePerGas': tip,
        'maxFeePerGas': price,
      }
    )
    return SignedTransaction(
      raw=signed.raw_transaction.to_0x_hex(), hash=signed.hash.to_0x_hex()
    )

  async def send_signed(self, transaction: SignedTransaction) -> str:
    """Send a signed transaction and return its hash, for `receipt`.

    Does not wait for it to be mined. After an error, the same signed transaction can be sent
    again: it cannot execute twice. A newly signed one can, unless it has the same nonce.

    Raises:
      LogicError: The client has no valid `rpc_url`.
      ApiError: The node answered with an error and did not show the transaction. Usually a
        refusal, but no proof of one: after a timeout, "already known" or an earlier send, it
        may still execute.
      NetworkError: The outcome is unknown, unless `sent` is `False`: then this call sent nothing.
    """
    try:
      sent = await self.node.call('eth_sendRawTransaction', transaction.raw)
    except ValidationError as error:
      raise NetworkError(
        'Cannot tell whether the node took the transaction', error
      ) from error
    except ApiError as refusal:
      try:
        known = await self.get(transaction.hash)
      except (ApiError, NetworkError, ValidationError) as error:
        raise NetworkError(
          'Cannot tell whether the node has the transaction', error
        ) from error
      if known is None:
        if type(refusal) is ApiError and refusal.args[1] is None:
          # A 408, a 5XX or a proxy's page: not the node's own refusal.
          raise NetworkError(
            'Cannot tell whether the node took the transaction', refusal
          ) from refusal
        raise
    else:
      if sent != transaction.hash:
        raise NetworkError('The node did not answer with the hash of the transaction')
    return transaction.hash

  async def receipt(self, hash: str) -> Receipt | None:
    """What a transaction did; `None` until it is mined, and for one the node never got.

    Raises:
      LogicError: The client has no valid `rpc_url`.
      ApiError: The node refused the read.
      NetworkError: The node could not be reached.
      ValidationError: The node answered with something else.
    """
    found = await self.node.call('eth_getTransactionReceipt', hash)
    if found is not None:
      receipt = parse_reply(Receipt, found)
      if receipt['transactionHash'].lower() != hash.lower():
        raise ValidationError('The node answered with another receipt')
      return receipt

  async def nonce(self, *, block: int | None = None) -> int:
    """The wallet's next transaction number, as the node sees it: it may not count a
    transaction just sent.

    Args:
      block: Count only the transactions mined up to this block. After a restart, one
        signed with this number cannot run beside one that is still on its way.

    Raises:
      AuthError: The client is public.
      LogicError: The client has no valid `rpc_url`.
      ApiError: The node refused the read.
      NetworkError: The node could not be reached.
      ValidationError: The node answered with something else.
    """
    if self.account is None:
      raise AuthError('A public client has no wallet: build it with `private_key`')
    count = await self.node.call(
      'eth_getTransactionCount',
      self.account.address,
      'pending' if block is None else hex(block),
    )
    return parse_quantity(count)

  async def get(self, hash: str) -> NodeTransaction | None:
    """The transaction with this hash, or `None` when the node does not have it. It may
    still reach the node later, so `None` does not mean it was never sent.

    Raises:
      LogicError: The client has no valid `rpc_url`.
      ApiError: The node refused the read.
      NetworkError: The node could not be reached.
      ValidationError: The node answered with something else.
    """
    found = await self.node.call('eth_getTransactionByHash', hash)
    if found is not None:
      transaction = parse_reply(NodeTransaction, found)
      if transaction['hash'].lower() != hash.lower():
        raise ValidationError('The node answered with another transaction')
      return transaction
