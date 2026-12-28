"""GMX's wire timestamps: epoch seconds (contracts, indexer, oracle), epoch milliseconds
(prices, stream) and ISO 8601 strings (order status)."""

from typing_extensions import Annotated, Any, Callable
from datetime import datetime, timezone

from pydantic import BeforeValidator, PlainSerializer

from typed_core.times import EpochConverter, IsoConverter


def from_wire(parse: Callable[[Any], datetime]) -> BeforeValidator:
  """Parse a value from the wire. A request already holds a `datetime`."""
  return BeforeValidator(
    lambda value: value if isinstance(value, datetime) else parse(value)
  )


timestamp_seconds = EpochConverter.seconds(tz=timezone.utc)
TimestampSeconds = Annotated[
  datetime,
  from_wire(timestamp_seconds.parse),
  PlainSerializer(timestamp_seconds.dump, when_used='json'),
]
"""An epoch-seconds timestamp, as a UTC `datetime`."""

timestamp_millis = EpochConverter.milliseconds(tz=timezone.utc)
TimestampMillis = Annotated[
  datetime,
  from_wire(timestamp_millis.parse),
  PlainSerializer(timestamp_millis.dump, when_used='json'),
]
"""An epoch-milliseconds timestamp, as a UTC `datetime`."""

timestamp_iso = IsoConverter()
TimestampIso = Annotated[
  datetime,
  from_wire(timestamp_iso.parse),
  PlainSerializer(timestamp_iso.dump, when_used='json'),
]
"""An RFC 3339 timestamp, as a UTC `datetime`."""
