"""gTrade's contract, called directly: market orders built without the Trading API, and
their outcome read from the chain."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
import logging

from typing_extensions import TYPE_CHECKING

from eth_abi.abi import encode

from typed_core.validation import validator

from . import abi
from .exc import ApiError, LogicError, NetworkError, ValidationError
from .node import Node, parse_bytes
from .trades import (
  Canceled,
  Filled,
  Log,
  OUTCOMES,
  PlacedOrder,
  Receipt,
  TraderState,
  opened,
  outcome_of,
  pending_of,
  placed_of,
)

if TYPE_CHECKING:
  from ..trading.schemas import TransactionRequest

logger = logging.getLogger(__name__)

NO_ADDRESS = '0x' + '0' * 40
MULTICALL3 = '0xcA11bde05977b3631167028862bE2a173976CA11'
"""The standard contract that answers several reads at one block."""
AGGREGATE = 'aggregate3((address,bool,bytes)[])'
ARB_SYS = '0x0000000000000000000000000000000000000064'
"""Arbitrum's own contract, which knows the chain's block number."""
BLOCK_NUMBER = 'arbBlockNumber()'
AHEAD = 4
"""How many numbers past the last known one are read for new trades and orders."""
PAGE = 500
"""How many trades, and how many orders, are read at once while searching for open ones."""
GAPS = 20
"""How many orders missing from the logs are read at once."""
PLACED_KINDS = ('open', 'close', 'increase', 'decrease')
"""The kinds of order that `orders` finds."""
REFERENCE_BYTES = 16

FACETS: Mapping[int, Mapping[str, Sequence[str]]] = {
  42161: {
    '0x19ed396a1b139f4388da15d805c37a249e69febb': abi.TRADING,
    '0x04ff5b96df0a3b759e026d6cb1ec53899970c5f9': abi.STORAGE,
    '0x04b221beb2008c0d011204f30e03becfba234391': [abi.MULTICALL],
    '0xeaa6cc77d860cd00a250fc6667afc0eb8e5b7a77': abi.CALLBACKS,
  },
  421614: {
    '0x373d454b356b7486fbebeb547c68f5b224121b53': abi.TRADING,
    '0xd34028a75e5d5405b65abaa01ce5bf5acc068c11': abi.STORAGE,
    '0xa66866dfd2f55cd92347cffccdff907aab27077a': [abi.MULTICALL],
    '0xab46c5a9300b9e1a495b7c870e17972bc6ba3123': abi.CALLBACKS,
  },
}
"""By chain id: the contract's code is spread over these addresses, each with the
functions it holds. Code at an address never changes, so an upgrade changes the address."""


@dataclass(kw_only=True)
class Contract:
  """Builds market orders and reads what became of them. On Arbitrum and its testnet.

  An order is one transaction, and the oracle fills or cancels it in another, about a
  second later:

  1. `state` reads the trader's trades and pending orders.
  2. `open_trade`, `close_trade` or `decrease_position` builds the call.
  3. `transactions.sign` runs it on the node first, and signs it only if it would pass.
  4. `transactions.send_signed` sends it, and `placed` finds the order once it is mined.
  5. When `state` no longer has it pending, `result` says how it ended.
  """

  node: Node = field(repr=False)
  chain_id: int
  diamond: str
  agent: str | None
  """The client's own address. It needs no delegation to trade for itself."""

  async def state(
    self, trader: str, *, since: TraderState | None = None
  ) -> TraderState:
    """Read what the contract holds for a trader.

    The contract finds a trade or an order by its number only, and counts the open ones.
    With the last state as `since`, those in it and the new ones are read, all in one call
    to the node. Without it, a trader with something open costs one more call, and one
    more again for every `PAGE` closed trades or done orders since the oldest open one.

    Raises:
      LogicError: The client's chain is not supported, or it has no valid `rpc_url`.
      ApiError: The node refused the read, or the contract no longer answers it.
      NetworkError: The node could not be reached, answered with a 5xx status, or is
        behind the block of `since`.
      ValidationError: The node or the contract answered with something else.
    """
    facets = FACETS.get(self.chain_id)
    if facets is None:
      raise LogicError(f'gTrade on chain {self.chain_id} is not supported here')
    known = {function: facet for facet, held in facets.items() for function in held}
    # The two that may fail are not needed to close.
    head = [
      (ARB_SYS, False, abi.call(BLOCK_NUMBER)),
      (self.diamond, True, abi.call(abi.GET_TIMEOUT)),
      (self.diamond, True, abi.call(abi.GET_DELEGATE, trader)),
      (self.diamond, False, abi.call(abi.GET_COUNTERS, trader, 0)),
      (self.diamond, False, abi.call(abi.GET_COUNTERS, trader, 1)),
      *(
        (self.diamond, False, abi.call(abi.FACET_ADDRESS, abi.selector(function)))
        for function in known
      ),
    ]
    trade_ids: Sequence[int] = []
    order_ids: Sequence[int] = []
    if since is not None:
      new_trades = range(since.next_trade, since.next_trade + AHEAD)
      new_orders = range(since.next_order, since.next_order + AHEAD)
      trade_ids = [*(row.index for row in since.trades), *new_trades]
      order_ids = [*(row.index for row in since.pending), *new_orders]
    items = self.reads(trader, trade_ids, order_ids)
    values = await self.read([*head, *items], block='latest')
    (block,) = abi.decode_values(['uint256'], values[0])
    timeout, delegate = 0, NO_ADDRESS
    if values[1]:
      (timeout,) = abi.decode_values(['uint16'], values[1])
    if values[2]:
      (delegate,) = abi.decode_values(['address'], values[2])
    next_trade, open_trades = abi.decode_values(['uint32', 'uint32'], values[3])
    next_order, open_orders = abi.decode_values(['uint32', 'uint32'], values[4])
    if since is not None and block < since.block:
      raise NetworkError(f'The node is at block {block}, behind {since.block}')
    code = {
      function: abi.decode_values(['address'], value)[0]
      for function, value in zip(known, values[5:])
    }
    trades, pending = opened(values[len(head) :], count=len(trade_ids))
    asked_trades, asked_orders = set(trade_ids), set(order_ids)
    older_trades = [i for i in reversed(range(next_trade)) if i not in asked_trades]
    older_orders = [i for i in reversed(range(next_order)) if i not in asked_orders]
    while True:
      trade_ids = older_trades[:PAGE] if len(trades) < open_trades else []
      order_ids = older_orders[:PAGE] if len(pending) < open_orders else []
      if not trade_ids and not order_ids:
        break
      del older_trades[: len(trade_ids)], older_orders[: len(order_ids)]
      items = self.reads(trader, trade_ids, order_ids)
      found = opened(await self.read(items, block=hex(block)), count=len(trade_ids))
      trades += found[0]
      pending += found[1]
    return TraderState(
      trader=trader,
      block=block,
      trades=sorted(trades, key=lambda row: row.index),
      pending=sorted(pending, key=lambda row: row.index),
      next_trade=next_trade,
      next_order=next_order,
      delegate=None if delegate == NO_ADDRESS else delegate,
      timeout_blocks=timeout,
      changed=[name for name, facet in known.items() if code[name] != facet],
      missing=[name for name in known if code[name] == NO_ADDRESS],
    )

  def reads(
    self, trader: str, trades: Sequence[int], orders: Sequence[int]
  ) -> Sequence[tuple[str, bool, bytes]]:
    """The reads of a trader's trades and orders, by number."""
    return [
      *(
        (self.diamond, False, abi.call(abi.GET_TRADE, trader, index))
        for index in trades
      ),
      *(
        (self.diamond, False, abi.call(abi.GET_PENDING_ORDER, (trader, index)))
        for index in orders
      ),
    ]

  async def read(
    self, calls: Sequence[tuple[str, bool, bytes]], *, block: str
  ) -> Sequence[bytes]:
    """Read several things at one block, in one call to the node: the bytes of each
    answer, empty for one that failed and may, as its second element says."""
    data = abi.selector(AGGREGATE) + encode(['(address,bool,bytes)[]'], [calls])
    call = {'to': MULTICALL3, 'data': '0x' + data.hex()}
    answer = parse_bytes(await self.node.call('eth_call', call, block))
    (answers,) = abi.decode_values(['(bool,bytes)[]'], answer)
    if len(answers) != len(calls):
      raise ValidationError('The node answered another number of reads')
    return [value if passed else b'' for passed, value in answers]

  def open_trade(
    self,
    state: TraderState,
    *,
    pair_index: int,
    long: bool,
    collateral: int,
    leverage: Decimal,
    expected_price: Decimal,
    max_slippage: Decimal,
    collateral_index: int = 3,
    reference: bytes | None = None,
  ) -> 'TransactionRequest':
    """The transaction with which the agent opens a position at market.

    Args:
      state: The trader's, just read.
      collateral: In the token's smallest unit: millionths, for USDC.
      leverage: At most 3 decimals.
      expected_price: At most 10 decimals. The order is cancelled when it would fill
        further than `max_slippage` from it.
      max_slippage: In percent, at most 3 decimals.
      collateral_index: The token to pay with. On both chains 3 is USDC.
      reference: 16 bytes of the caller's, to recognise the order by later. The contract
        does not read them.

    Raises:
      LogicError: gTrade replaced the contract's code since this version of the client:
        it opens nothing until it is updated.
      ValueError: An amount has too many decimals or is out of range.
    """
    if state.changed:
      raise LogicError(
        'gTrade upgraded its contract, and this version of typed-gtrade does not know the '
        f'new one: update it to open positions. Changed: {", ".join(state.changed)}'
      )
    trade = (
      state.trader,
      0,
      pair_index,
      abi.units(leverage, decimals=3, bits=24, name='leverage'),
      long,
      True,
      collateral_index,
      0,
      abi.units(collateral, decimals=0, bits=120, name='collateral'),
      abi.units(expected_price, decimals=10, bits=64, name='expected_price'),
      0,
      0,
      False,
      0,
      0,
    )
    slippage = abi.units(max_slippage, decimals=3, bits=16, name='max_slippage')
    action = abi.call(abi.OPEN_TRADE, trade, slippage, NO_ADDRESS)
    return self.delegated(state, action, reference=reference)

  def close_trade(
    self,
    state: TraderState,
    *,
    index: int,
    expected_price: Decimal,
    max_slippage: Decimal,
    reference: bytes | None = None,
  ) -> 'TransactionRequest':
    """The transaction with which the agent closes a whole position at market. It also
    stores `max_slippage` on the position, for this close and later ones.

    After an upgrade of the contract it is still built, with a warning, as long as the
    contract has the same functions.

    Args:
      state: The trader's, just read.
      index: The position's, from `state`.
      expected_price: At most 10 decimals.
      max_slippage: In percent, at most 3 decimals.
      reference: As in `open_trade`.

    Raises:
      LogicError: The contract no longer has one of the functions.
      ValueError: An amount has too many decimals or is out of range.
    """
    price = abi.units(expected_price, decimals=10, bits=64, name='expected_price')
    return self.closing(
      state,
      abi.CLOSE_TRADE,
      index,
      price,
      index=index,
      max_slippage=max_slippage,
      reference=reference,
    )

  def decrease_position(
    self,
    state: TraderState,
    *,
    index: int,
    collateral: int,
    expected_price: Decimal,
    max_slippage: Decimal,
    reference: bytes | None = None,
  ) -> 'TransactionRequest':
    """The transaction with which the agent closes part of a position at market, at the
    same leverage. Otherwise as `close_trade`.

    Args:
      state: The trader's, just read.
      index: The position's, from `state`.
      collateral: How much of the position's collateral to close, in the token's smallest
        unit.
      expected_price: At most 10 decimals.
      max_slippage: In percent, at most 3 decimals.
      reference: As in `open_trade`.

    Raises:
      LogicError: The contract no longer has one of the functions.
      ValueError: An amount has too many decimals or is out of range.
    """
    price = abi.units(expected_price, decimals=10, bits=64, name='expected_price')
    amount = abi.units(collateral, decimals=0, bits=120, name='collateral')
    return self.closing(
      state,
      abi.DECREASE_POSITION,
      index,
      amount,
      0,
      price,
      index=index,
      max_slippage=max_slippage,
      reference=reference,
    )

  def cancel_after_timeout(
    self, state: TraderState, *, order_index: int
  ) -> 'TransactionRequest':
    """The transaction with which the agent ends a pending order that the oracle did not
    answer within `state.timeout_blocks`. An open's collateral goes back to the trader.
    Until it is mined, the order can still fill.

    Raises:
      LogicError: The contract no longer has the function.
    """
    self.check_functions(state, abi.CANCEL_AFTER_TIMEOUT, abi.DELEGATED)
    return self.delegated(state, abi.call(abi.CANCEL_AFTER_TIMEOUT, order_index))

  def cancel_open_order(
    self, state: TraderState, *, index: int
  ) -> 'TransactionRequest':
    """The transaction with which the agent cancels a resting limit or stop order.

    Raises:
      LogicError: The contract no longer has the function.
    """
    self.check_functions(state, abi.CANCEL_OPEN_ORDER, abi.DELEGATED)
    return self.delegated(state, abi.call(abi.CANCEL_OPEN_ORDER, index))

  def closing(
    self,
    state: TraderState,
    function: str,
    *values: object,
    index: int,
    max_slippage: Decimal,
    reference: bytes | None,
  ) -> 'TransactionRequest':
    """Store the slippage on the position, then call `function`, in one transaction."""
    self.check_functions(
      state, function, abi.SET_CLOSING_SLIPPAGE, abi.MULTICALL, abi.DELEGATED
    )
    slippage = abi.units(max_slippage, decimals=3, bits=16, name='max_slippage')
    store = abi.call(abi.SET_CLOSING_SLIPPAGE, index, slippage)
    return self.delegated(
      state,
      abi.call(abi.MULTICALL, [store, abi.call(function, *values)]),
      reference=reference,
    )

  def check_functions(self, state: TraderState, *functions: str):
    """Check that the contract still has `functions`, and warn when it was upgraded."""
    if missing := [name for name in functions if name in state.missing]:
      raise LogicError(
        'gTrade upgraded its contract, which no longer has what this version of '
        f'typed-gtrade calls: {", ".join(missing)}'
      )
    if state.changed:
      logger.warning(
        'gTrade upgraded its contract: this version of typed-gtrade opens nothing on it. '
        'It still closes and cancels, since those functions take the same arguments. '
        'Update it'
      )

  def delegated(
    self, state: TraderState, action: bytes, *, reference: bytes | None = None
  ) -> 'TransactionRequest':
    """Wrap a trader's action in the call its agent makes, unless the trader is the agent,
    with the reference after it."""
    if reference is not None and len(reference) != REFERENCE_BYTES:
      raise ValueError(f'`reference` takes {REFERENCE_BYTES} bytes')
    if self.agent is None or state.trader.lower() != self.agent.lower():
      action = abi.call(abi.DELEGATED, state.trader, action)
    return {
      'to': self.diamond,
      'data': '0x' + (action + (reference or b'')).hex(),
      'chainId': self.chain_id,
    }

  async def receipt(self, transaction: str) -> Receipt | None:
    """What a transaction did; `None` until it is mined. One call to the node.

    Raises:
      As `state`.
    """
    found = await self.node.call('eth_getTransactionReceipt', transaction)
    if found is not None:
      receipt = validator(Receipt).python(found)
      if receipt['transactionHash'].lower() != transaction.lower():
        raise ValidationError('The node answered with another receipt')
      return receipt

  def placed(self, receipt: Receipt) -> PlacedOrder | None:
    """The market order a transaction placed; `None` when it reverted (`status` is `0x0`),
    placed none, or tells it in an event that this version of the client does not know."""
    if receipt['status'] == '0x1':
      for log in receipt['logs']:
        if log['address'].lower() == self.diamond.lower() and log['topics'][:1] in (
          [abi.topic(abi.MARKET_ORDER_INITIATED)],
          [abi.topic(abi.SIZE_UPDATE_INITIATED)],
        ):
          return placed_of(log)

  async def orders(
    self, state: TraderState, *, from_block: int
  ) -> Sequence[PlacedOrder]:
    """The market orders the trader placed from a block to that of `state`, oldest first:
    opens, closes and changes of size. Two calls to the node, which may limit the range,
    and more for a trader with many other orders there.

    Raises:
      As `state`; `NetworkError` too when one of them is missing from the node's logs, as
      when those are behind.
    """
    events = [abi.MARKET_ORDER_INITIATED, abi.SIZE_UPDATE_INITIATED]
    topic = '0x' + encode(['address'], [state.trader]).hex()
    logs = await self.logs(events, [topic], from_block=from_block, to_block=state.block)
    placed = [placed_of(log) for log in logs]
    found = {order.index for order in placed}
    lacking = [i for i in reversed(range(state.next_order)) if i not in found]
    # The contract keeps the block of an order that is done, and numbers them in time.
    while lacking:
      page, lacking = lacking[:GAPS], lacking[GAPS:]
      calls = self.reads(state.trader, [], page)
      for value in await self.read(calls, block=hex(state.block)):
        order = pending_of(abi.decode_values([abi.PENDING_ORDER], value)[0])
        if order.created_block < from_block:
          return placed
        elif order.kind in PLACED_KINDS:
          raise NetworkError(
            f'The node does not show order {order.index}, placed at block '
            f'{order.created_block}: its logs are behind, or gTrade changed the event'
          )
    return placed

  async def reference(self, transaction: str) -> bytes | None:
    """The reference in an order's transaction; `None` when it carries none. One call to
    the node.

    Raises:
      As `state`; `NetworkError` too when the node does not have the transaction.
    """
    found = await self.node.call('eth_getTransactionByHash', transaction)
    if not isinstance(found, dict):
      raise NetworkError(f'The node does not have transaction {transaction}')
    data = parse_bytes(found.get('input'))
    for function in (abi.DELEGATED, abi.OPEN_TRADE, abi.MULTICALL):
      if data[:4] == abi.selector(function):
        values = abi.decode_values(abi.arguments(function), data[4:])
        extra = data[len(abi.call(function, *values)) :]
        if len(extra) == REFERENCE_BYTES:
          return extra

  async def result(
    self, order: PlacedOrder, *, from_block: int, to_block: int
  ) -> Filled | Canceled | None:
    """How a market order ended, from the contract's events in a range of blocks; `None`
    when it did not end there. One call to the node, which may limit the range.

    An order ends between the last `state` that shows it pending and the first one, no
    older than `order.block`, that does not: those two blocks make a range of a few.

    Raises:
      As `state`.
    """
    logs = await self.logs(OUTCOMES, from_block=from_block, to_block=to_block)
    for log in logs:
      data = parse_bytes(log['data'])
      ((trader, index),) = abi.decode_values([abi.ORDER_ID], data)
      if (trader, index) == (order.trader.lower(), order.index):
        return outcome_of(log, data)

  async def logs(
    self,
    events: Sequence[str],
    topics: Sequence[str] = (),
    *,
    from_block: int,
    to_block: int,
  ) -> list[Log]:
    """The contract's logs of any of `events`, whose next topics are `topics`."""
    query = {
      'address': self.diamond,
      'topics': [[abi.topic(event) for event in events], *topics],
      'fromBlock': hex(from_block),
      'toBlock': hex(to_block),
    }
    return validator(list[Log]).python(await self.node.call('eth_getLogs', query))
