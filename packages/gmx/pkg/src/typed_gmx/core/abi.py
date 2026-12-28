"""Contract values by name: a function's parameters, written as in Solidity
(`address market, (uint256 min, uint256 max) price`), between typed dicts and the ABI's
bytes.

A tuple is a dict keyed by its fields' names, `bytes` are `0x`-prefixed hex, addresses
come back checksummed and integers are `int`, unscaled.
"""

from typing_extensions import Any, Mapping, Sequence
from dataclasses import dataclass, replace
from functools import cache

from eth_abi.abi import decode, encode
from eth_abi.exceptions import DecodingError, EncodingError
from eth_utils.address import to_checksum_address
from eth_utils.crypto import keccak

from .exc import BadRequest, ValidationError


@dataclass(frozen=True, kw_only=True)
class Param:
  """One parameter, or one field of a tuple."""

  name: str
  """Empty when it has none."""
  type: str
  """Its ABI type, without names: `(address,uint256)[]`."""
  fields: 'tuple[Param, ...]' = ()
  """The fields of a tuple, or of an array of them."""


def split(text: str) -> list[str]:
  """Split a parameter list at the commas outside any parentheses."""
  parts: list[str] = []
  depth = start = 0
  for i, char in enumerate(text):
    if char == ',' and depth == 0:
      parts.append(text[start:i])
      start = i + 1
    else:
      depth += (char == '(') - (char == ')')
  return [part.strip() for part in [*parts, text[start:]] if part.strip()]


@cache
def parse_params(text: str) -> tuple[Param, ...]:
  """Read a parameter list: `address dataStore, uint256 start`."""
  params: list[Param] = []
  for part in split(text):
    if part.startswith('('):
      inner, _, rest = part[1:].rpartition(')')
      suffix, _, name = rest.partition(' ')
      fields = parse_params(inner)
      type_ = f'({",".join(field.type for field in fields)}){suffix}'
      params.append(Param(name=name, type=type_, fields=fields))
    else:
      type_, _, name = part.partition(' ')
      params.append(Param(name=name, type=type_))
  return tuple(params)


@cache
def selector(signature: str) -> bytes:
  """The four bytes that name a function or an error."""
  return keccak(text=signature)[:4]


def to_abi(param: Param, value: Any) -> Any:
  """`value` as `eth_abi` encodes it."""
  if param.type.endswith(']'):
    item = replace(param, type=param.type[: param.type.rindex('[')])
    return [to_abi(item, element) for element in value]
  elif param.fields:
    return [to_abi(field, value[field.name]) for field in param.fields]
  elif param.type.startswith('bytes'):
    data = bytes.fromhex(value.removeprefix('0x'))
    size = param.type.removeprefix('bytes')
    if size and len(data) != int(size):  # `eth_abi` pads a short one: another key
      raise ValueError(f'{param.name} is not {size} bytes long')
    return data
  else:
    return value


def from_abi(param: Param, value: Any) -> Any:
  """`value` as `eth_abi` decoded it, with names."""
  if param.type.endswith(']'):
    item = replace(param, type=param.type[: param.type.rindex('[')])
    return [from_abi(item, element) for element in value]
  elif param.fields:
    return named(param.fields, value)
  elif param.type.startswith('bytes'):
    return '0x' + value.hex()
  elif param.type == 'address':
    return to_checksum_address(value)
  else:
    return value


def named(params: Sequence[Param], values: Sequence[Any]) -> dict[str, Any]:
  """Decoded `values` by the name of their parameter."""
  return {param.name: from_abi(param, v) for param, v in zip(params, values)}


def encode_params(inputs: str, values: Mapping[str, Any]) -> bytes:
  """The ABI encoding of `values`, by the names in `inputs`.

  Raises:
    BadRequest: A value does not fit its ABI type. Nothing was sent.
  """
  params = parse_params(inputs)
  try:
    return encode(
      [param.type for param in params],
      [to_abi(param, values[param.name]) for param in params],
    )
  except (EncodingError, ValueError) as error:
    raise BadRequest(f'Invalid request, not sent: {error}') from error


def encode_call(function: str, inputs: str, values: Mapping[str, Any]) -> str:
  """The calldata of `function(inputs)`, as `0x`-prefixed hex.

  Raises:
    BadRequest: A value does not fit its ABI type. Nothing was sent.
  """
  types = ','.join(param.type for param in parse_params(inputs))
  return '0x' + (selector(f'{function}({types})') + encode_params(inputs, values)).hex()


def decode_result(outputs: str, data: bytes) -> Any:
  """What a function answered: the value itself when it returns one, else a dict by name.

  Raises:
    ValidationError: `data` is something else.
  """
  params = parse_params(outputs)
  try:
    values = decode([param.type for param in params], data)
  except DecodingError as error:
    raise ValidationError(f'The contract did not answer with ({outputs})') from error
  if len(params) == 1:
    return from_abi(params[0], values[0])
  else:
    return named(params, values)
