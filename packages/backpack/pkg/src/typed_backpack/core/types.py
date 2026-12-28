"""Backpack's wire timestamp and date types."""

from typing_extensions import Annotated
from datetime import date, datetime, timezone
from pydantic import BeforeValidator, PlainSerializer

from typed_core.times import DateConverter, EpochConverter, IsoConverter

timestamp_seconds = EpochConverter.seconds(tz=timezone.utc)
timestamp_millis = EpochConverter.milliseconds(tz=timezone.utc)
timestamp_micros = EpochConverter.microseconds(tz=timezone.utc)
timestamp_iso = IsoConverter()
date_iso = DateConverter()


def parse_seconds(value: int | str | datetime) -> datetime:
  """Parse a timestamp of a response. Requests hold a `datetime` already."""
  return value if isinstance(value, datetime) else timestamp_seconds.parse(value)


def parse_millis(value: int | str | datetime) -> datetime:
  """Parse a timestamp of a response. Requests hold a `datetime` already."""
  return value if isinstance(value, datetime) else timestamp_millis.parse(value)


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
  BeforeValidator(timestamp_micros.parse),
  PlainSerializer(timestamp_micros.dump, when_used='json'),
]
"""A Unix timestamp in microseconds."""

TimestampIso = Annotated[
  datetime,
  BeforeValidator(timestamp_iso.parse),
  PlainSerializer(timestamp_iso.dump, when_used='json'),
]
"""An ISO 8601 timestamp. Backpack leaves the time zone out of some: they are UTC."""

DateIso = Annotated[
  date,
  BeforeValidator(date_iso.parse),
  PlainSerializer(date_iso.dump, when_used='json'),
]
"""A date without a time, as `YYYY-MM-DD`."""
