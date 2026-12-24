"""Turning an endpoint's `Request` value into wire-ready values."""

from typing_extensions import Any
from types import UnionType
import json

import pydantic
from typed_core.validation import validator

from ..exc import BadRequest


def dump_request(
  request: Any, request_type: type[Any] | UnionType | None
) -> dict[str, Any]:
  """Serialize a `Request` into JSON values, dropping the top-level fields set to `None`;
  `{}` for a parameterless call.

  Raises:
    BadRequest: The request does not match its type, for example by a misspelled field.
  """
  if request is None or request_type is None:
    return {}
  declared = validator(request_type)  # type: ignore[arg-type]
  try:
    # Dumping alone would silently drop a misspelled field.
    valid = declared.adapter.validate_python(request, extra='forbid')
  except pydantic.ValidationError as error:
    problem = '; '.join(
      f'{".".join(map(str, e["loc"]))}: {e["msg"]}'
      for e in error.errors(include_input=False, include_url=False)
    )
  else:
    values = json.loads(declared.dump(valid))
    return {key: value for key, value in values.items() if value is not None}
  # Raised out here, so that it does not carry the original error, whose text quotes the
  # input: that can hold an identity token.
  raise BadRequest(f'Not a valid request: {problem}')
