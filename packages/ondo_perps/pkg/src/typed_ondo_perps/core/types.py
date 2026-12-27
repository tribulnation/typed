"""Ondo Perps' wire timestamps: RFC 3339 text in responses, epoch milliseconds in filters,
and epoch seconds for candles.
"""

from typing_extensions import Annotated, Any, Callable
from datetime import date, datetime, timezone
from pydantic import BeforeValidator, PlainSerializer

from typed_core.times import DateConverter, EpochConverter, IsoConverter


def or_datetime(parse: Callable[[Any], datetime]) -> Callable[[Any], datetime]:
  """`parse`, for a wire timestamp, that also takes the `datetime` of a request."""
  return lambda value: value if isinstance(value, datetime) else parse(value)


timestamp_iso = IsoConverter()
TimestampIso = Annotated[
  datetime,
  BeforeValidator(timestamp_iso.parse),
  PlainSerializer(timestamp_iso.dump, when_used='json'),
]
"""An RFC 3339 timestamp field. Its nanoseconds are cut down to microseconds."""

timestamp_millis = EpochConverter.milliseconds(tz=timezone.utc)
TimestampMillis = Annotated[
  datetime,
  BeforeValidator(or_datetime(timestamp_millis.parse)),
  PlainSerializer(timestamp_millis.dump, when_used='json'),
]
"""An epoch-milliseconds timestamp field."""

timestamp_seconds = EpochConverter.seconds(tz=timezone.utc)
TimestampSeconds = Annotated[
  datetime,
  BeforeValidator(or_datetime(timestamp_seconds.parse)),
  PlainSerializer(timestamp_seconds.dump, when_used='json'),
]
"""An epoch-seconds timestamp field."""

date_iso = DateConverter()
DateIso = Annotated[
  date,
  BeforeValidator(date_iso.parse),
  PlainSerializer(date_iso.dump, when_used='json'),
]
"""A calendar date field."""
