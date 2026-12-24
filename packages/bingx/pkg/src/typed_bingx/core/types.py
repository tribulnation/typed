"""BingX's wire types for timestamps and numbers."""

from typing_extensions import Annotated, Any, TypeVar
from datetime import datetime, timezone
from decimal import Decimal
import json

from pydantic import (
  AfterValidator,
  BeforeValidator,
  PlainSerializer,
  SerializerFunctionWrapHandler,
  ValidationInfo,
  WrapSerializer,
)

from typed_core.times import EpochConverter, IsoConverter

timestamp_millis = EpochConverter.milliseconds(tz=timezone.utc)
timestamp_seconds = EpochConverter.seconds(tz=timezone.utc)
timestamp_iso = IsoConverter()


def parse_millis(value: Any) -> datetime:
  """Parse a timestamp of a response. Requests hold a `datetime` already."""
  return value if isinstance(value, datetime) else timestamp_millis.parse(value)


TimestampMillis = Annotated[
  datetime,
  BeforeValidator(parse_millis),
  PlainSerializer(timestamp_millis.dump, when_used='json'),
]
"""A Unix timestamp in milliseconds."""

TimestampSeconds = Annotated[
  datetime,
  BeforeValidator(timestamp_seconds.parse),
  PlainSerializer(timestamp_seconds.dump, when_used='json'),
]
"""A Unix timestamp in seconds."""

TimestampIso = Annotated[
  datetime,
  BeforeValidator(timestamp_iso.parse),
  PlainSerializer(timestamp_iso.dump, when_used='json'),
]
"""An ISO 8601 timestamp."""


def check_exact(value: Decimal, info: ValidationInfo) -> Decimal:
  """Refuse a number of a request that would be rounded when sent.

  It cannot be left to the serializer: in a union, pydantic ignores its errors and sends text.
  """
  if info.context == 'request' and Decimal(repr(float(value))) != value:
    raise ValueError('It has too many digits to be sent exactly')
  return value


JsonDecimal = Annotated[
  Decimal, AfterValidator(check_exact), PlainSerializer(float, when_used='json')
]
"""A JSON number. It is read exactly, and sent as a number: BingX refuses text inside the
JSON of an order. One that would be rounded is not sent."""


def dump_text(value: Any, dump: SerializerFunctionWrapHandler) -> str:
  """Write a value as JSON text."""
  return json.dumps(dump(value))


T = TypeVar('T')

JsonText = Annotated[T, WrapSerializer(dump_text, when_used='json')]
"""A value of a request that BingX wants as JSON text inside the JSON of an order."""
