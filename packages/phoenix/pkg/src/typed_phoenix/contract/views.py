"""What the exchange computes on-chain, read by simulating a transaction."""

from typing_extensions import Any, Literal, TypeVar
from dataclasses import dataclass, field
from base64 import b64decode
from decimal import Decimal
from struct import Struct

from ..core.exc import ValidationError
from ..core.instructions import (
  COMPUTE_BUDGET,
  ETERNAL,
  HAWKEYE,
  AccountMeta,
  discriminator,
  instruction,
  readonly,
  u32,
)
from ..core.node import Node
from ..core.transactions import MAX_COMPUTE_UNITS, compile_transaction, simulate
from ..core.units import usdc
from .exchange import Builder, Exchange, Market, find_market, price_of, size_of

FEE_PAYER = '9WzDXwBbmkg8ZTbNMqUxvQRAyrZzDsGYdLVL9zYtAWWM'
"""A funded wallet, which a simulation must name and never charges."""
BLOCKHASH = '11111111111111111111111111111111'
"""Replaced by the node."""

RiskState = Literal[
  'healthy', 'unhealthy', 'underwater', 'zero_collateral_no_positions'
]
RiskTier = Literal[
  'safe',
  'at_risk',
  'cancellable',
  'liquidatable',
  'backstop_liquidatable',
  'high_risk',
]
LiquidationStatus = Literal[
  'no_position', 'found', 'already_liquidatable', 'no_price_in_bounds'
]
PositionSide = Literal['flat', 'long', 'short']

RISK_STATES: tuple[RiskState, ...] = (
  'healthy',
  'unhealthy',
  'underwater',
  'zero_collateral_no_positions',
)
RISK_TIERS: tuple[RiskTier, ...] = (
  'safe',
  'at_risk',
  'cancellable',
  'liquidatable',
  'backstop_liquidatable',
  'high_risk',
)
LIQUIDATION_STATUSES: tuple[LiquidationStatus, ...] = (
  'no_position',
  'found',
  'already_liquidatable',
  'no_price_in_bounds',
)
POSITION_SIDES: tuple[PositionSide, ...] = ('flat', 'long', 'short')

T = TypeVar('T')

MARGIN = Struct('<8xHHBB?x3q6Q3q')
ASSET_MARGIN = Struct('<8xIH?xBB6x2q2Q4q5Q')
LIQUIDATION = Struct('<8xIHBB3QqQ')
BBO = Struct('<8xHB5x6Q')
FUNDING = Struct('<8xIHBx4q')


@dataclass(frozen=True, kw_only=True)
class Margin:
  """The margin of a trader account, in USDC."""

  positions: int
  """How many it has."""
  risk_state: RiskState
  risk_tier: RiskTier
  liquidatable: bool
  collateral: Decimal
  effective_collateral: Decimal
  """With the profit, loss and funding that count towards margin."""
  free_collateral: Decimal
  withdrawable: Decimal
  initial_margin: Decimal
  maintenance_margin: Decimal
  cancel_margin: Decimal
  """Below it, the account's orders are cancelled."""
  backstop_margin: Decimal
  high_risk_margin: Decimal
  unrealized_pnl: Decimal
  discounted_unrealized_pnl: Decimal
  """What of it counts towards margin."""
  unsettled_funding: Decimal


@dataclass(frozen=True, kw_only=True)
class AssetMargin:
  """The margin of one market in a trader account, in USDC."""

  active: bool
  """Whether there is a position or an order."""
  risk_state: RiskState
  risk_tier: RiskTier
  size: Decimal
  """In units of the asset; negative when short."""
  mark_price: Decimal
  entry_price: Decimal
  position_value: Decimal
  unrealized_pnl: Decimal
  discounted_unrealized_pnl: Decimal
  """What of it counts towards margin."""
  unsettled_funding: Decimal
  initial_margin: Decimal
  maintenance_margin: Decimal
  cancel_margin: Decimal
  backstop_margin: Decimal
  high_risk_margin: Decimal


@dataclass(frozen=True, kw_only=True)
class Liquidation:
  """Where a position is liquidated, all else equal."""

  status: LiquidationStatus
  side: PositionSide
  price: Decimal | None
  """`None` unless the status is `found`."""
  mark_price: Decimal
  entry_price: Decimal
  effective_collateral: Decimal
  """In USDC."""
  maintenance_margin: Decimal
  """In USDC."""


@dataclass(frozen=True, kw_only=True)
class Bbo:
  """The best prices of a market, on-chain market makers included."""

  bid: Decimal | None
  ask: Decimal | None
  mark: Decimal
  index: Decimal
  mark_slot: int
  """When the mark price was last updated."""
  index_slot: int
  """When the index price was last updated."""


@dataclass(frozen=True, kw_only=True)
class Funding:
  """The funding of one market in a trader account."""

  accumulated: Decimal | None
  """In USDC, or `None` without a position."""
  unsettled: Decimal | None
  """In USDC, or `None` without a position."""
  rate_bps: Decimal
  """The current rate, in hundredths of a percent."""
  projected_rate_bps: Decimal
  """The rate over one hour, in hundredths of a percent."""


@dataclass(kw_only=True)
class Views(Builder):
  """Reads what the exchange computes on-chain, on the user's own Solana node.

  Every one raises:

  - `LogicError`: the client has no valid `rpc_url`.
  - `ApiError`: the node refused, or the program did; `code` is the program error, such as
    `OracleMarkPriceUnavailable`.
  - `NetworkError`: the node could not be reached, or answered with a 5xx status.
  - `ValidationError`: the node answered with something else.
  - `ValueError`: the market does not exist.
  - `AuthError`: the view is of the wallet, and the client has none.
  """

  node: Node = field(default_factory=Node)

  async def margin(self, exchange: Exchange, *, subaccount: int = 0) -> Margin:
    """The margin of a trader account."""
    accounts = [*view_accounts(exchange), readonly(self._trader(subaccount))]
    fields = await self._read('margin', accounts, b'', MARGIN)
    _, positions, state, tier, liquidatable, *amounts = fields
    (
      collateral,
      effective,
      free,
      withdrawable,
      initial,
      maintenance,
      cancel,
      backstop,
      high_risk,
      unrealized,
      discounted,
      unsettled,
    ) = map(usdc, amounts)
    return Margin(
      positions=positions,
      risk_state=named(RISK_STATES, state),
      risk_tier=named(RISK_TIERS, tier),
      liquidatable=liquidatable,
      collateral=collateral,
      effective_collateral=effective,
      free_collateral=free,
      withdrawable=withdrawable,
      initial_margin=initial,
      maintenance_margin=maintenance,
      cancel_margin=cancel,
      backstop_margin=backstop,
      high_risk_margin=high_risk,
      unrealized_pnl=unrealized,
      discounted_unrealized_pnl=discounted,
      unsettled_funding=unsettled,
    )

  async def margin_for_asset(
    self, exchange: Exchange, symbol: str, *, subaccount: int = 0
  ) -> AssetMargin:
    """The margin of one market in a trader account."""
    market = find_market(exchange, symbol)
    accounts = [*view_accounts(exchange), readonly(self._trader(subaccount))]
    fields = await self._read(
      'margin_for_asset', accounts, asset_bytes(market), ASSET_MARGIN, magic='asset'
    )
    _, _, active, state, tier, size, _, mark, entry, *amounts = fields
    (
      value,
      unrealized,
      discounted,
      unsettled,
      initial,
      maintenance,
      cancel,
      backstop,
      high_risk,
    ) = map(usdc, amounts)
    return AssetMargin(
      active=active,
      risk_state=named(RISK_STATES, state),
      risk_tier=named(RISK_TIERS, tier),
      size=size_of(market, size),
      mark_price=price_of(market, mark),
      entry_price=entry_price(market, entry),
      position_value=value,
      unrealized_pnl=unrealized,
      discounted_unrealized_pnl=discounted,
      unsettled_funding=unsettled,
      initial_margin=initial,
      maintenance_margin=maintenance,
      cancel_margin=cancel,
      backstop_margin=backstop,
      high_risk_margin=high_risk,
    )

  async def liquidation_price(
    self, exchange: Exchange, symbol: str, *, subaccount: int = 0
  ) -> Liquidation:
    """The mark price at which a position is liquidated."""
    market = find_market(exchange, symbol)
    accounts = [*view_accounts(exchange), readonly(self._trader(subaccount))]
    fields = await self._read(
      'liquidation_price', accounts, asset_bytes(market), LIQUIDATION
    )
    _, _, status, side, price, mark, entry, collateral, maintenance = fields
    outcome: LiquidationStatus = named(LIQUIDATION_STATUSES, status)
    return Liquidation(
      status=outcome,
      side=named(POSITION_SIDES, side),
      price=price_of(market, price) if outcome == 'found' else None,
      mark_price=price_of(market, mark),
      entry_price=entry_price(market, entry),
      effective_collateral=usdc(collateral),
      maintenance_margin=usdc(maintenance),
    )

  async def bbo(self, exchange: Exchange, symbol: str) -> Bbo:
    """The best prices of a market."""
    market = find_market(exchange, symbol)
    accounts = [
      *view_accounts(exchange),
      readonly(market['marketPubkey']),
      readonly(market['splinePubkey']),
    ]
    fields = await self._read('bbo', accounts, b'', BBO)
    _, flags, bid, ask, mark, index, mark_slot, index_slot = fields
    return Bbo(
      bid=price_of(market, bid) if flags & 1 else None,
      ask=price_of(market, ask) if flags & 2 else None,
      mark=price_of(market, mark),
      index=price_of(market, index),
      mark_slot=mark_slot,
      index_slot=index_slot,
    )

  async def funding(
    self, exchange: Exchange, symbol: str, *, subaccount: int = 0
  ) -> Funding:
    """The funding of one market in a trader account."""
    market = find_market(exchange, symbol)
    accounts = [*view_accounts(exchange), readonly(self._trader(subaccount))]
    fields = await self._read('funding', accounts, asset_bytes(market), FUNDING)
    _, _, flags, accumulated, unsettled, rate, projected = fields
    return Funding(
      accumulated=usdc(accumulated) if flags & 1 else None,
      unsettled=usdc(unsettled) if flags & 2 else None,
      rate_bps=Decimal(rate).scaleb(-6),
      projected_rate_bps=Decimal(projected).scaleb(-6),
    )

  async def _read(
    self,
    name: str,
    accounts: list[AccountMeta],
    data: bytes,
    layout: Struct,
    *,
    magic: str | None = None,
  ) -> tuple[Any, ...]:
    """Simulate one view and unpack its reply.

    Args:
      magic: The name its reply starts with, when it is not the view's own.
    """
    view = instruction(HAWKEYE, accounts, discriminator(f'view_{name}') + data)
    limit = instruction(COMPUTE_BUDGET, [], b'\2' + u32(MAX_COMPUTE_UNITS))
    # The view last: each instruction clears what the one before returned.
    raw = compile_transaction([limit, view], payer=FEE_PAYER, blockhash=BLOCKHASH)
    returned = (await simulate(self.node, raw)).get('returnData')
    match returned:
      case {'programId': program, 'data': [str(encoded), 'base64']}:
        reply = b64decode(encoded)
        tag = discriminator(f'phoenix_hawkeye_{magic or name}', namespace='return')
        if program == HAWKEYE and reply[:8] == tag and len(reply) >= layout.size:
          return layout.unpack_from(reply)
    raise ValidationError(f'The node answered with no {name}')


def view_accounts(exchange: Exchange) -> list[AccountMeta]:
  """The accounts every view starts with."""
  keys = exchange['keys']
  return [
    readonly(key)
    for key in (
      ETERNAL,
      keys['globalConfig'],
      *keys['globalTraderIndex'],
      *keys['activeTraderBuffer'],
      keys['perpAssetMap'],
    )
  ]


def asset_bytes(market: Market) -> bytes:
  """The market a view is about."""
  return u32(market['assetId']) + bytes(4)


def entry_price(market: Market, quote_per_lot: int) -> Decimal:
  """The price of an entry kept in millionths of USDC per lot."""
  return usdc(quote_per_lot).scaleb(market['baseLotsDecimals'])


def named(names: tuple[T, ...], index: int) -> T:
  """The name of an enum value of a view.

  Raises:
    ValidationError: There is none, as after an upgrade of the program.
  """
  if index >= len(names):
    raise ValidationError(f'The view returned {index}, none of {names}')
  return names[index]
