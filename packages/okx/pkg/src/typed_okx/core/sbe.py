"""Simple Binary Encoding (SBE), as laid out by the XML schemas that OKX publishes."""

from typing_extensions import Any, Mapping, Self
from dataclasses import dataclass
from decimal import Decimal
from functools import cache
from pathlib import Path
from struct import Struct, calcsize, error as StructError
from xml.etree import ElementTree

from typed_core.exceptions import BadRequest, ValidationError

SCHEMAS = Path(__file__).parent / 'sbe_schemas'
HEADER = Struct('<HHHH')
"""Size of the fields, template, schema and version, before every message."""
GROUP = Struct('<HH')
"""Size of an entry and number of entries, before every repeating group."""
LENGTH = Struct('<H')
"""Length of a text, before it."""
FORMATS = {'int8': 'b', 'int16': 'h', 'int32': 'i', 'int64': 'q', 'char16': '16s'}
BOOLEANS = {'FALSE': False, 'TRUE': True}

EnumValues = Mapping[int, str | bool]
"""Names of an enum's values."""


@dataclass(frozen=True, kw_only=True)
class Field:
  """One field of fixed size."""

  name: str
  code: str
  """Format in `struct`."""
  absent: int | bytes | None
  """Value of an optional field without one: the lowest integer, or no text."""
  values: EnumValues
  """Empty if it is not an enum."""

  @classmethod
  def parse(cls, node: ElementTree.Element, enums: Mapping[str, EnumValues]) -> Self:
    """Read a `field` of a schema."""
    kind = node.attrib['type']
    code = 'b' if kind in enums else FORMATS[kind]
    if node.get('presence') != 'optional':
      absent = None
    elif kind == 'char16':
      absent = bytes(16)
    else:
      absent = -(1 << (8 * calcsize(code) - 1))
    return cls(
      name=node.attrib['name'], code=code, absent=absent, values=enums.get(kind, {})
    )

  def decode(self, raw: int | bytes) -> str | int:
    """Convert a value read. An enum value that the schema lacks stays a number."""
    if isinstance(raw, bytes):
      return raw.rstrip(b'\0').decode()
    else:
      return self.values.get(raw, raw)

  def encode(self, value: Any) -> int | bytes:
    """Convert a value to write."""
    if self.code == '16s':
      text = value.encode('ascii')
      if len(text) > 16:
        raise ValueError(f'{self.name} takes at most 16 characters')
      return text
    elif self.values:
      return {name: raw for raw, name in self.values.items()}[value]
    else:
      return value


@dataclass(frozen=True, kw_only=True)
class Block:
  """Fields of fixed size, then repeating groups, then texts."""

  struct: Struct
  fields: list[Field]
  groups: Mapping[str, 'Block']
  texts: list[str]

  @classmethod
  def parse(cls, node: ElementTree.Element, enums: Mapping[str, EnumValues]) -> Self:
    """Read a `message` or a `group` of a schema."""
    fields = [Field.parse(field, enums) for field in node.findall('field')]
    return cls(
      struct=Struct('<' + ''.join(field.code for field in fields)),
      fields=fields,
      groups={g.attrib['name']: cls.parse(g, enums) for g in node.findall('group')},
      texts=[text.attrib['name'] for text in node.findall('data')],
    )

  @property
  def scaled(self) -> bool:
    """Whether its exponents scale a number, unlike in an exponent update."""
    return bool(self.groups) or any(f.name.endswith('Mantissa') for f in self.fields)

  def decode(
    self, data: bytes, *, offset: int, size: int, scale: Mapping[str, Any] = {}
  ) -> tuple[dict[str, Any], int]:
    """Read a block, and return it with the offset of what follows.

    Args:
      data: The whole message.
      offset: Where the block starts.
      size: Size of its fields, larger than expected if a newer version added some.
      scale: Exponents of the enclosing block.
    """
    if size < self.struct.size:
      raise ValueError(f'{size} bytes of fields instead of {self.struct.size}')
    raw = {
      field.name: field.decode(value)
      for field, value in zip(self.fields, self.struct.unpack_from(data, offset))
      if value != field.absent
    }
    scale = {**scale, **{k: v for k, v in raw.items() if k.endswith('Exponent')}}
    out: dict[str, Any] = {}
    for name, value in raw.items():
      if name.endswith('Mantissa'):
        stem = name.removesuffix('Mantissa')
        # Its own exponent, or the one that all prices or sizes share.
        own = f'{stem}Exponent'
        exponent = scale[own if own in scale else f'{stem[-2:].lower()}Exponent']
        out[stem] = Decimal(f'{value}E{exponent}')
      elif not name.endswith('Exponent') or not self.scaled:
        out[name] = value
    offset += size
    for name, group in self.groups.items():
      size, count = GROUP.unpack_from(data, offset)
      offset += GROUP.size
      out[name] = []
      for _ in range(count):
        entry, offset = group.decode(data, offset=offset, size=size, scale=scale)
        out[name].append(entry)
    for name in self.texts:
      (length,) = LENGTH.unpack_from(data, offset)
      start = offset + LENGTH.size
      offset = start + length
      out[name] = data[start:offset].decode()
    if offset > len(data):
      raise ValueError('The message is cut')
    return out, offset

  def encode(self, message: Mapping[str, Any]) -> bytes:
    """Write the fields and groups. OKX takes no texts in requests."""
    raw = dict(message)
    for field in self.fields:
      stem = field.name.removesuffix('Mantissa')
      if stem != field.name and stem in raw:
        sign, digits, exponent = Decimal(raw[stem]).as_tuple()
        raw[field.name] = int(Decimal((sign, digits, 0)))
        raw[f'{stem}Exponent'] = exponent
    out = self.struct.pack(
      *(f.encode(raw[f.name]) if f.name in raw else f.absent for f in self.fields)
    )
    for name, group in self.groups.items():
      entries = [group.encode(entry) for entry in message[name]]
      out += GROUP.pack(group.struct.size, len(entries)) + b''.join(entries)
    return out


@dataclass(frozen=True, kw_only=True)
class Message:
  """One message of a schema."""

  template: int
  schema: int
  version: int
  block: Block


@cache
def messages() -> dict[str, Message]:
  """Every message of the schemas, by name."""
  out: dict[str, Message] = {}
  for path in SCHEMAS.glob('*.xml'):
    root = ElementTree.parse(path).getroot()
    enums = {
      enum.attrib['name']: {
        int(value.text or ''): BOOLEANS.get(value.attrib['name'], value.attrib['name'])
        for value in enum
      }
      for enum in root.iter('enum')
    }
    for node in root.findall('{*}message'):
      out[node.attrib['name']] = Message(
        template=int(node.attrib['id']),
        schema=int(root.attrib['id']),
        version=int(root.attrib['version']),
        block=Block.parse(node, enums),
      )
  return out


@cache
def names() -> dict[tuple[int, int], str]:
  """Name of each message, by schema and template: two schemas share an identifier."""
  return {(m.schema, m.template): name for name, m in messages().items()}


def decode(data: bytes) -> tuple[str, dict[str, Any]]:
  """Read a message, and return its name and its fields.

  A mantissa and its exponent become one `Decimal`, and an absent field is left out.

  Raises:
    ValidationError: The message is cut, is not in the schemas or has something after it.
  """
  try:
    size, template, schema, version = HEADER.unpack_from(data)
    name = names()[schema, template]
    message = messages()[name]
    out, end = message.block.decode(data, offset=HEADER.size, size=size)
    # A newer version may add groups or texts at the end.
    if end < len(data) and version <= message.version:
      raise ValueError(f'{len(data) - end} bytes after {name}')
  except (KeyError, ValueError, StructError) as e:
    raise ValidationError(f'Not an SBE message of the known schemas: {e!r}') from e
  return name, out


def encode(name: str, fields: Mapping[str, Any]) -> bytes:
  """Write the message called `name`.

  Raises:
    BadRequest: A value does not fit in its field. Nothing was sent.
  """
  message = messages()[name]
  try:
    body = message.block.encode(fields)
  except (ArithmeticError, ValueError, StructError) as e:
    raise BadRequest(f'Invalid request, not sent: {e}') from e
  size = message.block.struct.size
  return HEADER.pack(size, message.template, message.schema, message.version) + body
