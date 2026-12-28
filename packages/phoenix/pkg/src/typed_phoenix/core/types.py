"""Phoenix's wire types for timestamps and numbers."""

from typing_extensions import Annotated, Any
from datetime import date, datetime, timezone
from decimal import Decimal

from pydantic import AfterValidator, BeforeValidator, PlainSerializer, ValidationInfo

from typed_core.times import DateConverter, EpochConverter, IsoConverter
from typed_core.times.base import TimeConverter

timestamp_millis = EpochConverter.milliseconds(tz=timezone.utc)
timestamp_seconds = EpochConverter.seconds(tz=timezone.utc)
timestamp_iso = IsoConverter()
date_iso = DateConverter()


def parser(converter: TimeConverter[Any]) -> BeforeValidator:
  """Parse a wire timestamp. A request holds a `datetime` already."""

  def parse(value: Any) -> datetime:
    """Parse one value."""
    return value if isinstance(value, datetime) else converter.parse(value)

  return BeforeValidator(parse)


TimestampMillis = Annotated[
  datetime,
  parser(timestamp_millis),
  PlainSerializer(timestamp_millis.dump, when_used='json'),
]
"""A Unix timestamp in milliseconds."""

TimestampSeconds = Annotated[
  datetime,
  parser(timestamp_seconds),
  PlainSerializer(timestamp_seconds.dump, when_used='json'),
]
"""A Unix timestamp in seconds."""

TimestampIso = Annotated[
  datetime,
  parser(timestamp_iso),
  PlainSerializer(timestamp_iso.dump, when_used='json'),
]
"""An ISO 8601 timestamp."""


def parse_date(value: Any) -> date:
  """Parse a wire date. A request holds a `date` already."""
  if type(value) is date:
    return value
  else:
    return date_iso.parse(value)


DateIso = Annotated[
  date, BeforeValidator(parse_date), PlainSerializer(date_iso.dump, when_used='json')
]
"""A calendar date, `YYYY-MM-DD`."""


IntString = Annotated[int, PlainSerializer(str, when_used='json')]
"""An integer that travels as a string, since JSON readers can round one this large."""


def check_exact(value: Decimal, info: ValidationInfo) -> Decimal:
  """Refuse a number of a request that would be rounded when sent."""
  if info.context == 'request' and Decimal(repr(float(value))) != value:
    raise ValueError('It has too many digits to be sent exactly')
  return value


JsonDecimal = Annotated[
  Decimal, AfterValidator(check_exact), PlainSerializer(float, when_used='json')
]
"""A JSON number, read exactly and sent as a number."""
