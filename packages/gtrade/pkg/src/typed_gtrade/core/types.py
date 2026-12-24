"""gTrade's wire timestamp types: epoch milliseconds (Trading API, pricing), epoch
seconds (holding-rate history), ISO 8601 strings (Backend Global history rows) and plain
dates (referral rewards)."""

from typing_extensions import Annotated, Any, Callable
from datetime import date, datetime, timezone

from pydantic import BeforeValidator, PlainSerializer

from typed_core.times import DateConverter, EpochConverter, IsoConverter


def from_wire(parsed: type[date], parse: Callable[[Any], date]) -> BeforeValidator:
  """Parse a value from the wire. A request already holds a `parsed` one."""
  return BeforeValidator(
    lambda value: value if isinstance(value, parsed) else parse(value)
  )


timestamp_millis = EpochConverter.milliseconds(tz=timezone.utc)
TimestampMillis = Annotated[
  datetime,
  from_wire(datetime, timestamp_millis.parse),
  PlainSerializer(timestamp_millis.dump, when_used='json'),
]
"""An epoch-milliseconds timestamp, as a UTC `datetime`."""

timestamp_seconds = EpochConverter.seconds(tz=timezone.utc)
TimestampSeconds = Annotated[
  datetime,
  from_wire(datetime, timestamp_seconds.parse),
  PlainSerializer(timestamp_seconds.dump, when_used='json'),
]
"""An epoch-seconds timestamp, as a UTC `datetime`."""

timestamp_iso = IsoConverter()
TimestampIso = Annotated[
  datetime,
  from_wire(datetime, timestamp_iso.parse),
  PlainSerializer(timestamp_iso.dump, when_used='json'),
]
"""An RFC 3339 timestamp, as a UTC `datetime`."""

date_iso = DateConverter()
DateIso = Annotated[
  date,
  from_wire(date, date_iso.parse),
  PlainSerializer(date_iso.dump, when_used='json'),
]
"""A calendar date, `YYYY-MM-DD` on the wire."""
