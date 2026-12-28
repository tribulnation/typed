"""Orders split over time."""

from decimal import Decimal

from ..core.events import Side
from ..core.instructions import (
  ETERNAL,
  FLICKER,
  HAWKEYE,
  SYSTEM,
  AccountMeta,
  Instruction,
  address_bytes,
  derive,
  discriminator,
  global_state,
  instruction,
  option,
  payer,
  permission_account,
  readonly,
  signer,
  u8,
  u32,
  u64,
  u128,
  writable,
)
from .exchange import (
  Builder,
  Exchange,
  Market,
  find_market,
  lots,
  program_accounts,
)
from .packets import (
  SELF_TRADES,
  SelfTrade,
  choice_byte,
  flags_byte,
  price_bytes,
  side_byte,
  slot_bytes,
)

PLACE_FOR_OTHERS = 1 << 13
"""The permission to place the wallet's market orders."""


class Twap(Builder):
  """Builds the instructions of TWAP orders, one at a time for each market.

  First, once, `enable`, and `create_account` for each market. A service of Phoenix then
  sends each order when it is due.
  """

  def _account(self, market: Market, subaccount: int) -> str:
    """Where the TWAP order of a market is kept."""
    return derive(
      FLICKER,
      b'flicker',
      address_bytes(ETERNAL),
      address_bytes(self._owner),
      b'\0' + u8(subaccount),
      u32(market['assetId']),
    )

  def enable(self) -> list[Instruction]:
    """Let the TWAP program place the wallet's market orders. Needed once, and only the
    wallet itself can sign it.

    Raises:
      AuthError: The client has no wallet.
    """
    permission = permission_account(self._owner, global_state(FLICKER))
    create = [
      *program_accounts(),
      payer(self._signing_key),
      writable(permission),
      readonly(self._owner),
      readonly(global_state(FLICKER)),
      readonly(SYSTEM),
    ]
    grant = [
      *program_accounts(),
      writable(permission),
      signer(self._signing_key),
      readonly(global_state(FLICKER)),
    ]
    data = u64(PLACE_FOR_OTHERS) + option(None) + option(None)
    return [
      instruction(ETERNAL, create, discriminator('create_permission')),
      instruction(ETERNAL, grant, discriminator('set_permission') + data),
    ]

  def create_account(
    self, exchange: Exchange, symbol: str, *, subaccount: int = 0
  ) -> Instruction:
    """Make room for the TWAP orders of a market. It costs a deposit in SOL, which
    `close_account` gives back.

    Raises:
      ValueError: The market does not exist.
      AuthError: The client has no wallet.
    """
    market = find_market(exchange, symbol)
    accounts = [
      readonly(global_state(FLICKER)),
      readonly(ETERNAL),
      writable(self._account(market, subaccount)),
      readonly(self._trader(subaccount)),
      payer(self._signing_key),
      readonly(SYSTEM),
      readonly(log_authority()),
      readonly(FLICKER),
    ]
    data = discriminator('create_twap_account') + u32(market['assetId'])
    return instruction(FLICKER, accounts, data)

  def place(
    self,
    exchange: Exchange,
    symbol: str,
    *,
    side: Side,
    size: Decimal,
    count: int,
    interval: int,
    max_slippage_bps: int,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    reduce_only: bool = False,
    self_trade: SelfTrade = 'abort',
    client_id: int = 0,
    last_valid_slot: int | None = None,
    subaccount: int = 0,
  ) -> Instruction:
    """Start a TWAP order: `count` market orders of `size` each, the first one at once.

    Args:
      exchange: What `client.exchange.get()` returned.
      symbol: The market, such as `SOL`.
      side: `bid` to buy, `ask` to sell.
      size: Of each order, in units of the asset.
      count: How many orders.
      interval: The slots between two orders, of about 0.4 seconds each.
      max_slippage_bps: How far from the best price each may trade, in hundredths of a
        percent.
      min_price: Do not trade below it. By default, any price.
      max_price: Do not trade above it. By default, any price.
      reduce_only: Only reduce the position.
      self_trade: What to do when one would trade with one of your own orders.
      client_id: Any number of your own, below 2**128, for all the orders.
      last_valid_slot: The last slot it runs in. By default it does not expire. The first
        order is placed even after it.
      subaccount: 0 is the cross-margin account, others are isolated.

    Raises:
      ValueError: A price is off tick, the size off lot, a count, interval or slot is
        not positive, or the market does not exist.
      AuthError: The client has no wallet.
    """
    if count < 1 or interval < 1:
      raise ValueError('The count and the interval must be positive')
    market = find_market(exchange, symbol)
    order = (
      u64(1)
      + side_byte(side)
      + bytes(7)
      + u64(0)
      + u64(lots(market, size))
      + u64(0) * 3
      + choice_byte('self_trade', self_trade, SELF_TRADES)
      + bytes(7)
      + u64(0)
      + u128(client_id)
      + u64(0)
      + flags_byte(reduce_only)
      + bytes(7)
      + u64(0) * 2
      + bytes(32)
    )
    data = (
      discriminator('place_twap_order')
      + u64(interval)
      + u64(count)
      + u64(max_slippage_bps)
      + price_bytes(market, min_price)
      + price_bytes(market, max_price)
      + order
      + option(None)
      + slot_bytes(last_valid_slot)
      + u8(0)
    )
    accounts = [
      readonly(global_state(FLICKER)),
      readonly(ETERNAL),
      readonly(HAWKEYE),
      readonly(log_authority()),
      writable(self._account(market, subaccount)),
      signer(self._signing_key),
      readonly(FLICKER),
      *self._child_accounts(exchange, market, subaccount),
    ]
    return instruction(FLICKER, accounts, data)

  def _child_accounts(
    self, exchange: Exchange, market: Market, subaccount: int
  ) -> list[AccountMeta]:
    """The accounts of each market order, placed by the TWAP program."""
    accounts = self._order_accounts(exchange, market, subaccount=subaccount)
    delegate = [
      readonly(global_state(FLICKER)),
      writable(permission_account(self._owner, global_state(FLICKER))),
    ]
    return [*accounts[:3], *delegate, *accounts[4:]]

  def cancel(
    self, exchange: Exchange, symbol: str, *, subaccount: int = 0
  ) -> Instruction:
    """Stop the TWAP order of a market. What it traded stays traded.

    Raises:
      ValueError: The market does not exist.
      AuthError: The client has no wallet.
    """
    market = find_market(exchange, symbol)
    accounts = [
      readonly(global_state(FLICKER)),
      readonly(ETERNAL),
      readonly(log_authority()),
      writable(self._account(market, subaccount)),
      signer(self._signing_key),
      readonly(FLICKER),
      # Which position authority may sign. The program needs it, though Phoenix's SDK omits it.
      readonly(self._trader(subaccount)),
    ]
    return instruction(FLICKER, accounts, discriminator('cancel_twap_order'))

  def close_account(
    self, exchange: Exchange, symbol: str, *, subaccount: int = 0
  ) -> Instruction:
    """Close the account of a market with no TWAP order running, and return its deposit to
    the wallet.

    Raises:
      ValueError: The market does not exist.
      AuthError: The client has no wallet.
    """
    market = find_market(exchange, symbol)
    accounts = [
      readonly(global_state(FLICKER)),
      readonly(ETERNAL),
      writable(self._account(market, subaccount)),
      writable(self._owner),
      readonly(log_authority()),
      readonly(FLICKER),
    ]
    return instruction(FLICKER, accounts, discriminator('close_inactive_twap_account'))


def log_authority() -> str:
  """The account that signs the TWAP program's events."""
  return derive(FLICKER, b'log')
