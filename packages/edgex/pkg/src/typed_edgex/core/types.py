"""edgeX's wire timestamps, all UTC epochs: milliseconds almost everywhere (sent as strings),
seconds in an asset flow's `expireTime` (sent as a number).
"""

from typing_extensions import Annotated, Any
from datetime import datetime, timezone

from pydantic import BeforeValidator, PlainSerializer
from typed_core.times import EpochConverter

timestamp_seconds = EpochConverter.seconds(tz=timezone.utc)


def parse_seconds(value: Any) -> datetime:
  """Parse a timestamp of a response. A request holds a `datetime` already."""
  return value if isinstance(value, datetime) else timestamp_seconds.parse(value)


TimestampSeconds = Annotated[
  datetime,
  BeforeValidator(parse_seconds),
  PlainSerializer(timestamp_seconds.dump, when_used='json'),
]
"""An epoch-seconds timestamp field."""

timestamp_millis = EpochConverter.milliseconds(tz=timezone.utc)


def parse_millis(value: Any) -> datetime:
  """Parse a timestamp of a response. A request holds a `datetime` already."""
  return value if isinstance(value, datetime) else timestamp_millis.parse(value)


def dump_millis(value: datetime) -> str:
  """Epoch milliseconds as the decimal string edgeX sends and takes."""
  return str(timestamp_millis.dump(value))


TimestampMillis = Annotated[
  datetime,
  BeforeValidator(parse_millis),
  PlainSerializer(dump_millis, when_used='json'),
]
"""An epoch-milliseconds timestamp field."""
