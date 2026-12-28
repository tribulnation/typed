"""Turning an endpoint's `Request` value into what goes on the wire."""

from typing_extensions import Any, Container, Mapping
from types import UnionType
from urllib.parse import quote, urlencode
import json

import pydantic

from typed_core.validation import validator

from .exc import BadRequest


def dump_request(request: Any, request_type: type | UnionType | None) -> dict[str, Any]:
  """Check a `Request` against its type, and serialize it by its declared formats.

  Raises:
    BadRequest: The request does not match its type: a wrong value, a missing field or an
      unknown one, at any depth. Nothing was sent.
  """
  if request is None or request_type is None:
    return {}
  # `validator` is typed for a class, but a union of request shapes validates the same way.
  checker = validator(request_type)  # type: ignore[arg-type]
  try:
    # By default an unknown field is dropped: a misspelled stop loss would be lost.
    valid = checker.adapter.validate_python(request, extra='forbid')
    return checker.adapter.dump_python(valid, mode='json')
  except pydantic.ValidationError as error:
    problem = '; '.join(
      f'{".".join(map(str, e["loc"]))}: {e["msg"]}'
      for e in error.errors(include_input=False, include_url=False)
    )
  # Raised out here so that it does not carry the original error, which quotes the input.
  raise BadRequest(f'Invalid request, not sent: {problem}')


def integers_as_strings(value: Any) -> Any:
  """`value` with every integer in it as a string, as GMX's JSON bodies take amounts.

  It refuses an amount sent as a JSON number, and accepts a string for the few plain
  numbers (`slippage`, `twapConfig.parts`), so all integers go the same way.
  """
  if isinstance(value, dict):
    return {key: integers_as_strings(item) for key, item in value.items()}
  elif isinstance(value, list):
    return [integers_as_strings(item) for item in value]
  elif isinstance(value, int) and not isinstance(value, bool):
    return str(value)
  else:
    return value


def json_body(values: Mapping[str, Any], *, verbatim: Container[str]) -> bytes:
  """The JSON body for `values`, integers as strings except inside the `verbatim` fields."""
  body = {
    key: value if key in verbatim else integers_as_strings(value)
    for key, value in values.items()
  }
  return json.dumps(body, separators=(',', ':')).encode()


def fill_path(path: str, values: dict[str, Any]) -> str:
  """Substitute every `{name}` placeholder in `path`, taking its value out of `values`.

  Raises:
    BadRequest: A value would name another path: with an empty key, `/orders/{key}` is the
      list of all orders. Nothing was sent.
  """
  while '{' in path:
    before, _, rest = path.partition('{')
    name, _, after = rest.partition('}')
    value = str(values.pop(name))
    if value in ('', '.', '..'):
      raise BadRequest(f'Invalid request, not sent: {name} is {value!r}')
    path = before + quote(value, safe='') + after
  return path


def encode_query(values: Mapping[str, Any]) -> str:
  """The query string for `values`: lists as repeated keys, booleans as `true`/`false`."""
  items = {
    key: str(value).lower() if isinstance(value, bool) else value
    for key, value in values.items()
  }
  return urlencode(items, doseq=True)
