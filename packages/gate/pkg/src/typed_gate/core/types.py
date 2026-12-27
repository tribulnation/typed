"""Gate's wire timestamp and date types."""

from typing_extensions import Annotated
from datetime import date, datetime, timezone
from decimal import Decimal
from pydantic import BeforeValidator, PlainSerializer

from typed_core.times import DateConverter, EpochConverter, IsoConverter

timestamp_seconds = EpochConverter.seconds(tz=timezone.utc)
timestamp_millis = EpochConverter.milliseconds(tz=timezone.utc)
timestamp_micros = EpochConverter.microseconds(tz=timezone.utc)
timestamp_iso = IsoConverter()
date_iso = DateConverter()

Epoch = str | int | float | Decimal | datetime
"""A timestamp of a response, or the `datetime` that a request holds already."""


def parse_seconds(value: Epoch) -> datetime:
  """Parse a timestamp in seconds, which may have decimals."""
  return value if isinstance(value, datetime) else timestamp_seconds.parse(str(value))


def parse_millis(value: Epoch) -> datetime:
  """Parse a timestamp in milliseconds, which may have decimals."""
  return value if isinstance(value, datetime) else timestamp_millis.parse(str(value))


def parse_micros(value: Epoch) -> datetime:
  """Parse a timestamp in microseconds."""
  return value if isinstance(value, datetime) else timestamp_micros.parse(str(value))


def parse_iso(value: str | datetime) -> datetime:
  """Parse an RFC 3339 timestamp."""
  return value if isinstance(value, datetime) else timestamp_iso.parse(value)


def parse_date(value: str | date) -> date:
  """Parse a date."""
  return value if isinstance(value, date) else date_iso.parse(value)


TimestampSeconds = Annotated[
  datetime,
  BeforeValidator(parse_seconds),
  PlainSerializer(timestamp_seconds.dump, when_used='json'),
]
"""A Unix timestamp in seconds."""

TimestampMillis = Annotated[
  datetime,
  BeforeValidator(parse_millis),
  PlainSerializer(timestamp_millis.dump, when_used='json'),
]
"""A Unix timestamp in milliseconds."""

TimestampMicros = Annotated[
  datetime,
  BeforeValidator(parse_micros),
  PlainSerializer(timestamp_micros.dump, when_used='json'),
]
"""A Unix timestamp in microseconds."""

TimestampIso = Annotated[
  datetime,
  BeforeValidator(parse_iso),
  PlainSerializer(timestamp_iso.dump, when_used='json'),
]
"""An RFC 3339 timestamp."""

DateIso = Annotated[
  date,
  BeforeValidator(parse_date),
  PlainSerializer(date_iso.dump, when_used='json'),
]
"""A date without a time, as `YYYY-MM-DD`."""
