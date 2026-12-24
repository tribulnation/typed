"""Turning an endpoint's `Request` value into wire-ready values: the path, the query
string and the JSON body bytes. Every transport sends exactly what these return."""

from typing_extensions import Any, Mapping
from decimal import Decimal
from types import UnionType
from urllib.parse import quote, urlencode
import json

import pydantic

from typed_core.decimals import plain
from typed_core.validation import validator

from ..exc import BadRequest, LogicError


def dump_request(request: Any, request_type: type | UnionType | None) -> dict[str, Any]:
  """Check a `Request` against its type and serialize it, applying every declared format's
  serializer (`datetime` to epoch milliseconds, `Decimal` to a plain-notation string),
  into a plain dict; `{}` for a parameterless call.

  A `Decimal` passed where the type also accepts `str` is dumped in plain notation too
  (`0.0000001`, never `1E-7`): the Trading API's decimal pattern refuses exponents.

  Raises:
    BadRequest: The request does not match its type: a wrong value, a missing field or an
      unknown one, at any depth. Nothing is sent, and the message leaves the values out.
  """
  if request is None:
    return {}
  if request_type is None:
    return dict(request)
  # `validator` is typed for a class, but a union of request shapes validates the same way.
  declared = validator(request_type)  # type: ignore[arg-type]
  try:
    # Serializing alone drops an unknown field, so a misspelled stop loss would be lost.
    valid = declared.adapter.validate_python(request, extra='forbid')
    return plain_decimals(valid, json.loads(declared.dump(valid)))
  except pydantic.ValidationError as error:
    # A `value_error` carries the text of our own parsers, which can quote the value.
    problem = '; '.join(
      f'{".".join(map(str, e["loc"]))}: '
      + ('Invalid value' if e['type'] == 'value_error' else e['msg'])
      for e in error.errors(include_input=False, include_url=False)
    )
  except (ValueError, OverflowError, OSError):
    problem = 'a value in it is out of range or cannot be written as JSON'
  # Raised out here so that it does not carry the original error, which quotes the input.
  raise BadRequest(f'Invalid request, not sent: {problem}')


def plain_decimals(original: Any, dumped: Any) -> Any:
  """Walk `original` and its JSON dump together, replacing the dump of every `Decimal`
  in `original` with its plain-notation string."""
  if isinstance(original, Decimal) and isinstance(dumped, str):
    return plain(original)
  if isinstance(original, Mapping) and isinstance(dumped, dict):
    return {
      key: plain_decimals(original[key], value) if key in original else value
      for key, value in dumped.items()
    }
  if (
    isinstance(original, list | tuple)
    and isinstance(dumped, list)
    and len(original) == len(dumped)
  ):
    return [plain_decimals(item, value) for item, value in zip(original, dumped)]
  return dumped


def path_value(value: Any) -> str:
  """One path segment value: lists comma-joined (`pairs,groups`), everything else as a
  string, percent-encoded so a `/` stays inside its segment (`BTC%2FUSD`)."""
  if isinstance(value, list | tuple):
    value = ','.join(str(item) for item in value)
  return quote(str(value), safe=',')


def fill_path(path: str, values: dict[str, Any]) -> str:
  """Substitute every `{name}` placeholder in `path`, removing each used value from
  `values`; what remains is the query string or the body.

  Raises:
    LogicError: A placeholder has no value.
  """
  while (start := path.find('{')) != -1:
    end = path.index('}', start)
    name = path[start + 1 : end]
    if values.get(name) is None:
      raise LogicError(f'Missing path parameter {name!r} for {path!r}')
    path = path[:start] + path_value(values.pop(name)) + path[end + 1 :]
  return path


def query_value(value: Any) -> str:
  """One query value: booleans as `true`/`false`, everything else as a string."""
  if isinstance(value, bool):
    return 'true' if value else 'false'
  return str(value)


def encode_query(values: Mapping[str, Any]) -> str:
  """The query string for `values`, in order: `None` dropped, lists as repeated keys."""
  items: list[tuple[str, str]] = []
  for key, value in values.items():
    if value is None:
      continue
    if isinstance(value, list | tuple):
      items.extend((key, query_value(item)) for item in value if item is not None)
    else:
      items.append((key, query_value(value)))
  return urlencode(items)


def json_body(values: Mapping[str, Any]) -> bytes:
  """The JSON body bytes for `values`: compact, keys sorted, UTF-8.

  The Trading API hashes the body bytes it receives and never re-serializes them, so any
  stable form verifies as long as these exact bytes are what is signed and sent. Sorted
  and compact is also the canonical (RFC 8785) form, so the body verifies even against a
  server that canonicalized it first.
  """
  return json.dumps(
    values, separators=(',', ':'), sort_keys=True, ensure_ascii=False
  ).encode()
