"""OKX's wire timestamp and date types."""

from typing_extensions import Annotated
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pydantic import BeforeValidator, PlainSerializer

from typed_core.times import DateConverter, EpochConverter, IsoConverter
from typed_core.times.base import TimeConverter


@dataclass(kw_only=True)
class EpochStringConverter(TimeConverter[str]):
  """Converter for epoch timestamps sent as numeral strings, as OKX does everywhere."""

  epoch: EpochConverter
  """Converter for the same timestamp as a number."""

  def parse(self, value: str | int) -> datetime:
    """Parse a numeral string, or a number, into a `datetime`."""
    return self.epoch.parse(value)

  def dump(self, dt: datetime) -> str:
    """Convert a `datetime` to a numeral string."""
    return str(self.epoch.dump(dt))

  def now(self) -> str:
    """The current time, in wire format."""
    return str(self.epoch.now())


timestamp_millis = EpochStringConverter(
  epoch=EpochConverter.milliseconds(tz=timezone.utc)
)


def parse_millis(value: str | int | datetime) -> datetime:
  """Parse a timestamp of a response. Requests hold a `datetime` already."""
  return value if isinstance(value, datetime) else timestamp_millis.parse(value)


TimestampMillis = Annotated[
  datetime,
  BeforeValidator(parse_millis),
  PlainSerializer(timestamp_millis.dump, when_used='json'),
]
"""A Unix timestamp in milliseconds, sent as a string."""


timestamp_micros = EpochConverter.microseconds(tz=timezone.utc)


def parse_micros(value: str | int | datetime) -> datetime:
  """Parse a timestamp of an SBE response. Requests hold a `datetime` already."""
  return value if isinstance(value, datetime) else timestamp_micros.parse(value)


TimestampMicros = Annotated[
  datetime,
  BeforeValidator(parse_micros),
  PlainSerializer(timestamp_micros.dump, when_used='json'),
]
"""A Unix timestamp in microseconds, sent as a number. Only SBE has it."""


timestamp_iso = IsoConverter()


def parse_iso(value: str | datetime) -> datetime:
  """Parse a timestamp of a response. Requests hold a `datetime` already."""
  return value if isinstance(value, datetime) else timestamp_iso.parse(value)


TimestampIso = Annotated[
  datetime,
  BeforeValidator(parse_iso),
  PlainSerializer(timestamp_iso.dump, when_used='json'),
]
"""An RFC 3339 timestamp."""


date_iso = DateConverter()


def parse_date(value: str | date) -> date:
  """Parse a date of a response. Requests hold a `date` already."""
  return value if isinstance(value, date) else date_iso.parse(value)


DateIso = Annotated[
  date,
  BeforeValidator(parse_date),
  PlainSerializer(date_iso.dump, when_used='json'),
]
"""A date without a time, as `YYYY-MM-DD`."""
