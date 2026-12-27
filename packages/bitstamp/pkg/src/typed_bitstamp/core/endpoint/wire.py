"""Turning the parameters of an endpoint into what goes on the wire."""

from typing_extensions import Any, cast
from types import UnionType
from urllib.parse import quote
import json
import re

import pydantic

from typed_core.validation import validator

from ..exc import BadRequest


def dump(
  request: object | None, request_type: type | UnionType | None
) -> dict[str, Any]:
  """Serialize parameters through their declared type; empty if there are none.

  Raises:
    BadRequest: The parameters do not fit the type. Nothing was sent.
  """
  if request is None:
    return {}
  else:
    adapter = validator(cast(type, request_type)).adapter
    try:
      # Without `forbid`, a misspelled field would be dropped and the rest sent.
      valid = adapter.validate_python(request, extra='forbid')
      return json.loads(adapter.dump_json(valid))
    except pydantic.ValidationError as error:
      # A `value_error` comes from a date parser, whose text can quote the input.
      problem = '; '.join(
        f'{".".join(map(str, e["loc"]))}: '
        + ('Invalid date or time' if e['type'] == 'value_error' else e['msg'])
        for e in error.errors(include_input=False, include_url=False)
      )
    except ValueError:
      problem = 'a value in it cannot be written exactly as JSON'
    # Raised out here, without the original error, which quotes the input: that can hold
    # addresses and names.
    raise BadRequest(f'Invalid request, not sent: {problem}')


def fill(template: str, params: dict[str, Any]) -> str:
  """Fill the `{name}` placeholders of a path, taking them out of `params`.

  Raises:
    BadRequest: A value is empty, `.` or `..`, which would make it another path: that of
      canceling one market's orders would cancel all. Nothing was sent.
  """

  def value(match: re.Match[str]) -> str:
    text = str(params.pop(match[1]))
    if text in ('', '.', '..'):
      raise BadRequest(f'Invalid request, not sent: {match[1]} is {text!r}')
    return quote(text, safe='')

  return re.sub(r'\{(\w+)\}', value, template)
