"""Prices and sizes: whole ticks and lots on-chain, USDC and units of the asset here."""

from decimal import Decimal
from fractions import Fraction

USDC_DECIMALS = 6
SOL_DECIMALS = 9


def whole(value: Decimal, unit: Fraction, name: str) -> int:
  """How many times `unit` fits in `value`.

  Raises:
    TypeError: `value` is not a `Decimal`.
    ValueError: `value` is not positive, or not a multiple of `unit`.
  """
  if not isinstance(value, Decimal):
    raise TypeError(f'The {name} must be a Decimal, not {type(value).__name__}')
  if not value.is_finite() or value <= 0:
    raise ValueError(f'The {name} must be positive, not {value}')
  count = Fraction(value) / unit
  if count.denominator != 1:
    raise ValueError(f'The {name} {value} is not a multiple of {float(unit):g}')
  return count.numerator


def to_ticks(price: Decimal, *, tick_size: int, decimals: int) -> int:
  """The ticks in a price.

  Raises:
    ValueError: It does not fall on a tick.
  """
  tick = tick_size * Fraction(10) ** (decimals - USDC_DECIMALS)
  return whole(price, tick, 'price')


def to_lots(size: Decimal, *, decimals: int) -> int:
  """The lots in a size.

  Raises:
    ValueError: It is not a whole number of lots.
  """
  return whole(size, Fraction(10) ** -decimals, 'size')


def to_atoms(amount: Decimal, *, decimals: int) -> int:
  """The smallest units of a token in an amount.

  Raises:
    ValueError: It has more decimals than the token.
  """
  return whole(amount, Fraction(10) ** -decimals, 'amount')


def from_ticks(ticks: int, *, tick_size: int, decimals: int) -> Decimal:
  """The price of some ticks."""
  return Decimal(ticks * tick_size).scaleb(decimals - USDC_DECIMALS)


def from_lots(lots: int, *, decimals: int) -> Decimal:
  """The size of some lots."""
  return Decimal(lots).scaleb(-decimals)


def usdc(atoms: int) -> Decimal:
  """An amount of USDC."""
  return Decimal(atoms).scaleb(-USDC_DECIMALS)
