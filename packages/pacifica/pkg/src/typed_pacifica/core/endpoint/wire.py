"""Turning an endpoint's `Request` value into wire-ready values."""

from typing_extensions import Any, Iterable, Mapping
from types import UnionType
from urllib.parse import quote

import pydantic

from typed_core.validation import validator

from ..exc import BadRequest


def dump_request(request: Any, request_type: type | UnionType | None) -> dict[str, Any]:
  """Check a `Request` against its type and serialize it into a plain dict; `{}` for a
  parameterless call.

  Raises:
    BadRequest: It does not match its type, down to an unknown field, or a number in it is
      a float. Nothing was sent.
  """
  if request_type is None:
    return {}
  refuse_floats(request)
  # `validator` is typed for a class, but a union of request shapes validates the same way.
  adapter = validator(request_type).adapter  # type: ignore[arg-type]
  try:
    # A type ignores unknown fields by default: a misspelled stop loss would be left out.
    valid = adapter.validate_python(request, extra='forbid')
    return adapter.dump_python(valid, mode='json', warnings='error')
  except pydantic.ValidationError as error:
    problem = '; '.join(
      f'{".".join(map(str, e["loc"]))}: {e["msg"]}'
      for e in error.errors(include_input=False, include_url=False)
    )
  except (OverflowError, ValueError):
    problem = 'a value in it cannot be written as JSON'
  # Raised out here, so that it does not carry the original error, whose text quotes the
  # input: that can hold a private key.
  raise BadRequest(f'Invalid request, not sent: {problem}')


def refuse_floats(value: Any):
  """Check that no number in `value` is a float: it cannot hold most prices and amounts
  exactly, and would be rounded before it is signed.

  Raises:
    BadRequest: There is a float, or an iterable other than a list or tuple, which could
      hide one.
  """
  if isinstance(value, float):
    raise BadRequest(f'{value!r} is a float: use a Decimal or a string')
  elif isinstance(value, Mapping):
    for item in value.values():
      refuse_floats(item)
  elif isinstance(value, list | tuple):
    for item in value:
      refuse_floats(item)
  elif isinstance(value, Iterable) and not isinstance(value, str | bytes):
    raise BadRequest(f'A {type(value).__name__} cannot be sent: use a list')


def fill_path(path: str, values: dict[str, Any]) -> str:
  """Substitute `{name}` placeholders in `path`, removing each used value from `values`."""
  for name in [name for name in values if f'{{{name}}}' in path]:
    path = path.replace(f'{{{name}}}', quote(str(values.pop(name)), safe=''))
  return path
