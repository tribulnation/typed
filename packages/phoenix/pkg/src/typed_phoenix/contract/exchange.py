"""The exchange's accounts and markets, as `client.exchange.get()` returns them."""

from typing_extensions import ReadOnly, Sequence
from dataclasses import dataclass
from decimal import Decimal

from typed_core.validation import TypedDict

from ..core.exc import AuthError
from ..core.instructions import (
  ETERNAL,
  LOG_AUTHORITY,
  AccountMeta,
  readonly,
  signer,
  trader_account,
  writable,
)
from ..core.units import from_lots, from_ticks, to_lots, to_ticks


class Authorities(TypedDict):
  """The keys that govern the exchange."""

  rootAuthority: ReadOnly[str]
  riskAuthority: ReadOnly[str]
  marketAuthority: ReadOnly[str]


class ExchangeKeys(TypedDict):
  """The accounts all markets share."""

  globalConfig: ReadOnly[str]
  currentAuthorities: ReadOnly[Authorities]
  canonicalMint: ReadOnly[str]
  globalVault: ReadOnly[str]
  perpAssetMap: ReadOnly[str]
  globalTraderIndex: ReadOnly[Sequence[str]]
  activeTraderBuffer: ReadOnly[Sequence[str]]
  withdrawQueue: ReadOnly[str]


class Market(TypedDict):
  """One market."""

  symbol: ReadOnly[str]
  assetId: ReadOnly[int]
  marketPubkey: ReadOnly[str]
  splinePubkey: ReadOnly[str]
  tickSize: ReadOnly[int]
  baseLotsDecimals: ReadOnly[int]


class Exchange(TypedDict):
  """What the builders need to know of the exchange."""

  keys: ReadOnly[ExchangeKeys]
  markets: ReadOnly[Sequence[Market]]


def find_market(exchange: Exchange, symbol: str) -> Market:
  """The market named `symbol`.

  Raises:
    ValueError: There is none.
  """
  for market in exchange['markets']:
    if market['symbol'] == symbol:
      return market
  raise ValueError(f'There is no market {symbol}')


def ticks(market: Market, price: Decimal) -> int:
  """The ticks in a price."""
  return to_ticks(
    price, tick_size=market['tickSize'], decimals=market['baseLotsDecimals']
  )


def lots(market: Market, size: Decimal) -> int:
  """The lots in a size."""
  return to_lots(size, decimals=market['baseLotsDecimals'])


def price_of(market: Market, ticks: int) -> Decimal:
  """The price of some ticks."""
  return from_ticks(
    ticks, tick_size=market['tickSize'], decimals=market['baseLotsDecimals']
  )


def size_of(market: Market, lots: int) -> Decimal:
  """The size of some lots."""
  return from_lots(lots, decimals=market['baseLotsDecimals'])


def program_accounts() -> list[AccountMeta]:
  """The accounts that start every instruction of the exchange."""
  return [readonly(ETERNAL), readonly(LOG_AUTHORITY)]


def config_accounts(exchange: Exchange) -> list[AccountMeta]:
  """The accounts of an instruction that only reads the exchange's configuration."""
  return [*program_accounts(), readonly(exchange['keys']['globalConfig'])]


def index_accounts(exchange: Exchange) -> list[AccountMeta]:
  """The accounts that hold every trader's state."""
  keys = exchange['keys']
  return [
    writable(key) for key in (*keys['globalTraderIndex'], *keys['activeTraderBuffer'])
  ]


def book_accounts(market: Market) -> list[AccountMeta]:
  """The accounts orders of a market match against."""
  return [writable(market['marketPubkey']), writable(market['splinePubkey'])]


@dataclass(kw_only=True)
class Builder:
  """Who the instructions are for."""

  authority: str | None = None
  """The wallet that owns the trader accounts."""
  signer: str | None = None
  """The key that signs, when it is not the wallet itself but its position authority."""

  @property
  def _owner(self) -> str:
    """The wallet that owns the trader accounts.

    Raises:
      AuthError: There is none.
    """
    if self.authority is None:
      raise AuthError('This needs a wallet: build the client with `authority`')
    return self.authority

  @property
  def _signing_key(self) -> str:
    """The key that signs."""
    return self._owner if self.signer is None else self.signer

  def _trader(self, subaccount: int) -> str:
    """The address of one of the wallet's trader accounts."""
    return trader_account(self._owner, subaccount)

  def _order_accounts(
    self, exchange: Exchange, market: Market, *, subaccount: int
  ) -> list[AccountMeta]:
    """The accounts of an instruction that places or cancels orders."""
    keys = exchange['keys']
    return [
      *program_accounts(),
      writable(keys['globalConfig']),
      signer(self._signing_key),
      writable(self._trader(subaccount)),
      writable(keys['perpAssetMap']),
      *index_accounts(exchange),
      *book_accounts(market),
    ]
