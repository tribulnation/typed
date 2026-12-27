"""Bitstamp's wire types. Timestamps are in UTC."""

from typing_extensions import Annotated, Any, Callable, TypeVar
from datetime import date, datetime, timezone
from decimal import Decimal
from pydantic import BeforeValidator, PlainSerializer

from typed_core.times import DateConverter, EpochConverter, IsoConverter

T = TypeVar('T')


def parser(type: type[T], parse: Callable[[Any], T]) -> BeforeValidator:
  """Parse the value of a reply. A request already holds a `type`, which is kept."""
  return BeforeValidator(
    lambda value: value if isinstance(value, type) else parse(value)
  )


def exact_float(value: Decimal) -> float:
  """Convert a decimal to the number that JSON will carry.

  Raises:
    ValueError: That number would not be exactly `value`.
  """
  number = float(value)
  if not value.is_finite() or Decimal(repr(number)) != value:
    raise ValueError(f'A JSON number cannot carry {value} exactly.')
  return number


JsonDecimal = Annotated[Decimal, PlainSerializer(exact_float, when_used='json')]
"""A `Decimal` sent as a JSON number, or refused if it has too many digits for one."""

date_iso = DateConverter()
DateIso = Annotated[
  date,
  parser(date, date_iso.parse),
  PlainSerializer(date_iso.dump, when_used='json'),
]
"""A date without a time, as text."""

timestamp_iso = IsoConverter()
TimestampIso = Annotated[
  datetime,
  parser(datetime, timestamp_iso.parse),
  PlainSerializer(timestamp_iso.dump, when_used='json'),
]
"""A date and time as text, with or without an offset."""

timestamp_seconds = EpochConverter.seconds(tz=timezone.utc)
TimestampSeconds = Annotated[
  datetime,
  parser(datetime, timestamp_seconds.parse),
  PlainSerializer(timestamp_seconds.dump, when_used='json'),
]
"""A Unix timestamp in seconds."""

timestamp_millis = EpochConverter.milliseconds(tz=timezone.utc)
TimestampMillis = Annotated[
  datetime,
  parser(datetime, timestamp_millis.parse),
  PlainSerializer(timestamp_millis.dump, when_used='json'),
]
"""A Unix timestamp in milliseconds."""

timestamp_micros = EpochConverter.microseconds(tz=timezone.utc)
TimestampMicros = Annotated[
  datetime,
  parser(datetime, timestamp_micros.parse),
  PlainSerializer(timestamp_micros.dump, when_used='json'),
]
"""A Unix timestamp in microseconds."""
