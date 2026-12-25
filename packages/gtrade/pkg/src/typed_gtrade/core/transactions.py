"""Signing and sending transactions to gTrade's contract, through the user's own RPC node."""

from typing_extensions import TYPE_CHECKING, Any
from dataclasses import dataclass, field
from datetime import datetime, timezone
import asyncio

from eth_account.signers.local import LocalAccount

from typed_core.validation import TypedDict, validator

from .exc import ApiError, AuthError, LogicError, NetworkError, ValidationError
from .node import Node, parse_quantity
from .types import timestamp_millis

if TYPE_CHECKING:
  from ..trading.schemas import PreparedTransaction, TransactionRequest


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


def is_past(time: datetime | int) -> bool:
  """Whether `time` has passed: a datetime, or the raw milliseconds of an unvalidated
  response."""
  if not isinstance(time, datetime):
    time = timestamp_millis.parse(time)
  return time <= datetime.now(timezone.utc)


@dataclass(kw_only=True)
class Transactions:
  """Signs calls to gTrade's contract with the client's agent key and sends them."""

  account: LocalAccount | None = field(default=None, repr=False)
  chain_id: int
  diamond: str
  """The chain's gTrade contract, the only one `sign` signs calls to."""
  node: Node
  """A node of the client's chain."""

  async def sign(
    self,
    transaction: 'PreparedTransaction | TransactionRequest',
    *,
    nonce: int | None = None,
    max_fee_per_gas: int | None = None,
  ) -> SignedTransaction:
    """Sign a transaction with the client's agent key, without sending it.

    Only a call to gTrade's contract that sends no ETH is signed. What the call does is not
    checked: `data` is signed as it is. When it has no `gas`, as those of `contract`, the node
    runs it first, and one that would fail is not signed.

    Pass both `nonce` and `max_fee_per_gas` to sign without calling the node, unless the
    transaction has no `gas` (a `delegationTx` never does). Without a `nonce`,
    send each transaction before signing the next one: until then the node gives both the
    same nonce, and only one could execute. Even then the node may not count it yet: in quick
    succession, pass `nonce` and count it yourself.

    Args:
      transaction: What `contract` built, the `transaction` a write answered with, or an
        agent's `delegationTx` (on a client built with the master wallet as `agent`).
      nonce: The wallet's next transaction number. Read from the node by default.
      max_fee_per_gas: The highest gas price to accept, in wei: the wallet must hold enough
        to pay it, but is charged the block's own price. By default, twice the latest
        block's.

    Raises:
      AuthError: The client has no agent key.
      LogicError: The transaction has expired, is for another chain or contract, or sends
        ETH; or a value has to be read from the node and the client has no valid `rpc_url`.
      ApiError: The node refused a read, or the transaction would fail: then `code` is the
        contract's error, such as `InsufficientCollateral`.
      NetworkError: The node could not be reached, or answered with a 5xx status.
      ValidationError: The node answered a read with something else.
    """
    if self.account is None:
      raise AuthError('Signing needs an agent key: build the client with `agent`.')
    if transaction['chainId'] != self.chain_id:
      raise LogicError(
        f'The transaction is for chain {transaction["chainId"]}, the client for {self.chain_id}'
      )
    if transaction['to'].lower() != self.diamond.lower():
      raise LogicError(f'The transaction is not to gTrade but to {transaction["to"]}')
    if 'value' in transaction and transaction['value'] != '0':
      raise LogicError(f'The transaction sends ETH: {transaction["value"]} wei')
    if 'expiresAt' in transaction and is_past(transaction['expiresAt']):
      raise LogicError(
        'The prepared transaction has expired: prepare it again. If this one may have been '
        'sent, sign the new one with its nonce'
      )
    address = self.account.address
    call = {'from': address, 'to': self.diamond, 'data': transaction['data']}
    prepared_gas = transaction.get('gas')

    async def gas() -> int:
      """The gas limit."""
      if prepared_gas is None:
        # The price of posting the data can rise before it is mined. Unused gas costs nothing.
        return parse_quantity(await self.node.call('eth_estimateGas', call)) * 5 // 4
      else:
        return int(prepared_gas)

    async def next_nonce() -> int:
      """The wallet's next transaction number."""
      if nonce is None:
        return await self.nonce()
      else:
        return nonce

    async def fee_cap() -> int:
      """The highest gas price to accept."""
      if max_fee_per_gas is None:
        block = await self.node.call('eth_getBlockByNumber', 'latest', False)
        fee = block.get('baseFeePerGas') if isinstance(block, dict) else None
        return 2 * parse_quantity(fee)
      else:
        return max_fee_per_gas

    gas_limit, number, max_fee = await asyncio.gather(gas(), next_nonce(), fee_cap())
    signed = self.account.sign_transaction(
      {
        'type': 2,
        'chainId': self.chain_id,
        'nonce': number,
        'to': call['to'],
        'data': call['data'],
        'value': 0,
        'gas': gas_limit,
        'maxPriorityFeePerGas': 0,
        'maxFeePerGas': max_fee,
      }
    )
    return SignedTransaction(
      raw=signed.raw_transaction.to_0x_hex(), hash=signed.hash.to_0x_hex()
    )

  async def send_signed(self, transaction: SignedTransaction) -> str:
    """Send a signed transaction and return its hash, for `trading.orders.submit`.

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
    except ApiError:
      try:
        known = await self.get(transaction.hash)
      except (ApiError, NetworkError, ValidationError) as error:
        raise NetworkError(
          'Cannot tell whether the node has the transaction', error
        ) from error
      if known is None:
        raise
    else:
      if sent != transaction.hash:
        raise NetworkError('The node did not answer with the hash of the transaction')
    return transaction.hash

  async def nonce(self, *, block: int | None = None) -> int:
    """The agent wallet's next transaction number, as the node sees it: it may not count a
    transaction just sent.

    Args:
      block: Count only the transactions mined up to this block. After a restart, one
        signed with this number cannot run beside one that is still on its way.

    Raises:
      AuthError: The client has no agent key.
      LogicError: The client has no valid `rpc_url`.
      ApiError: The node refused the read.
      NetworkError: The node could not be reached, or answered with a 5xx status.
      ValidationError: The node answered with something else.
    """
    if self.account is None:
      raise AuthError("The nonce is the agent's: build the client with `agent`.")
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
      NetworkError: The node could not be reached, or answered with a 5xx status.
      ValidationError: The node answered with something else.
    """
    found = await self.node.call('eth_getTransactionByHash', hash)
    if found is not None:
      try:
        transaction = validator(NodeTransaction).python(found)
      except ValidationError:
        # Its message quotes the reply, which may repeat the node's URL.
        raise ValidationError('The node answered with no transaction') from None
      if transaction['hash'].lower() != hash.lower():
        raise ValidationError('The node answered with another transaction')
      return transaction
