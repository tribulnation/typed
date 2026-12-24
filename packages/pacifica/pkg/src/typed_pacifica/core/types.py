"""Pacifica's wire timestamps: epoch milliseconds, and for a few fields epoch seconds
or RFC 3339 text."""

from typing_extensions import Annotated, Any
from datetime import datetime, timezone
from pydantic import BeforeValidator, PlainSerializer

from typed_core.times import EpochConverter, IsoConverter

timestamp_millis = EpochConverter.milliseconds(tz=timezone.utc)


def parse_millis(value: Any) -> datetime:
  """A `datetime`, as a request holds, or a wire timestamp parsed into one."""
  return value if isinstance(value, datetime) else timestamp_millis.parse(value)


TimestampMillis = Annotated[
  datetime,
  BeforeValidator(parse_millis),
  PlainSerializer(timestamp_millis.dump, when_used='json'),
]
"""An epoch-milliseconds timestamp field."""

timestamp_seconds = EpochConverter.seconds(tz=timezone.utc)
TimestampSeconds = Annotated[
  datetime,
  BeforeValidator(timestamp_seconds.parse),
  PlainSerializer(timestamp_seconds.dump, when_used='json'),
]
"""An epoch-seconds timestamp field: when an agent key's IP list was made or changed."""

timestamp_iso = IsoConverter()
TimestampIso = Annotated[
  datetime,
  BeforeValidator(timestamp_iso.parse),
  PlainSerializer(timestamp_iso.dump, when_used='json'),
]
"""An RFC 3339 timestamp field, such as when a two-factor method was added."""
