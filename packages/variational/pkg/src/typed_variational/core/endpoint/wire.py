"""Turning an endpoint's `Request` value into wire-ready values."""

from typing_extensions import Any
from types import UnionType
from urllib.parse import quote

import pydantic

from typed_core.validation import validator

from ..exc import BadRequest


def dump_request(
  request: Any, request_type: type[Any] | UnionType | None
) -> dict[str, Any]:
  """Check a `Request` against its type and serialize it into JSON values; `{}` for a
  parameterless call.

  Raises:
    BadRequest: It does not match its type, for example by a misspelled field. Nothing was
      sent.
  """
  if request_type is None:
    return {}
  # `validator` is typed for a class, but a union of request shapes validates the same way.
  adapter = validator(request_type).adapter  # type: ignore[arg-type]
  try:
    # A type ignores unknown fields by default: a misspelled stop loss would be left out.
    valid = adapter.validate_python(request, extra='forbid')
  except pydantic.ValidationError as error:
    problem = '; '.join(
      f'{".".join(map(str, e["loc"]))}: {e["msg"]}'
      for e in error.errors(include_url=False)
    )
    raise BadRequest(f'Invalid request, not sent: {problem}') from error
  return adapter.dump_python(valid, mode='json')


def fill_path(path: str, values: dict[str, Any]) -> str:
  """Substitute `{name}` placeholders in `path`, removing each used value from `values`.

  Raises:
    BadRequest: A value is empty, `.` or `..`, which would make it another path.
  """
  for name in [name for name in values if f'{{{name}}}' in path]:
    value = str(values.pop(name))
    if value in ('', '.', '..'):
      raise BadRequest(f'Invalid request, not sent: {name} cannot be {value!r}')
    path = path.replace(f'{{{name}}}', quote(value, safe=''))
  return path
