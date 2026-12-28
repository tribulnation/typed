"""Turning the parameters of a call into what is sent."""

from typing_extensions import Any, Mapping
from types import UnionType
from urllib.parse import quote

import pydantic

from typed_core.validation import validator

from ..exc import BadRequest


def dump_request(request: Any, request_type: type | UnionType | None) -> dict[str, Any]:
  """Check a request against its type and serialize it; `{}` without parameters.

  Raises:
    BadRequest: It does not match its type, down to an unknown field, or has a float or an
      empty list. Nothing was sent.
  """
  if request_type is None:
    return {}
  check_values(request)
  # `validator` is typed for a class, but a union of requests validates the same way.
  adapter = validator(request_type).adapter  # type: ignore[arg-type]
  try:
    valid = adapter.validate_python(request, extra='forbid', context='request')
    return adapter.dump_python(valid, mode='json', warnings='error')
  except pydantic.ValidationError as error:
    problem = '; '.join(
      f'{".".join(map(str, e["loc"]))}: {e["msg"]}'
      for e in error.errors(include_input=False, include_url=False)
    )
  # Raised out here, so that it does not carry the original error, which quotes the input.
  raise BadRequest(f'Invalid request, not sent: {problem}')


def check_values(value: Any):
  """Check that `value` has no float, which cannot hold most prices exactly, and no empty
  list, which could be read as "all".

  Raises:
    BadRequest: There is one.
  """
  if isinstance(value, float):
    raise BadRequest(f'{value!r} is a float: use a Decimal')
  elif isinstance(value, list | tuple) and not value:
    raise BadRequest('A list in the request is empty')
  elif isinstance(value, Mapping):
    for item in value.values():
      check_values(item)
  elif isinstance(value, list | tuple):
    for item in value:
      check_values(item)


def fill_path(path: str, values: dict[str, Any]) -> str:
  """Fill the `{name}` placeholders of `path`, removing each value used from `values`.

  Raises:
    ValueError: A value is empty, `.` or `..`, which would lead to another route. Nothing
      was sent.
  """
  for name in [name for name in values if f'{{{name}}}' in path]:
    value = str(values.pop(name))
    if value in ('', '.', '..'):
      raise ValueError(f'{name} cannot be {value!r}')
    path = path.replace(f'{{{name}}}', quote(value, safe=''))
  return path
