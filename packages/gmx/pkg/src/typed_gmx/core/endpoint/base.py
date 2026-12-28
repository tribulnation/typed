"""What every endpoint shares: the client it calls through, and how replies are validated."""

from typing_extensions import Any, Generic, Protocol, Self, TypeVar
from dataclasses import dataclass
from types import UnionType

from typed_core.validation import validator

T = TypeVar('T', default=Any)


class Client(Protocol):
  """What every transport is: a context manager that opens lazily."""

  validate: bool
  """Whether to validate replies by default."""

  async def __aenter__(self) -> Self: ...

  async def __aexit__(self, exc_type, exc_value, traceback): ...


C = TypeVar('C', bound=Client)


@dataclass(frozen=True, kw_only=True)
class Endpoint(Generic[C]):
  """Base class of every endpoint, and of the groups that hold them."""

  client: C

  async def __aenter__(self) -> Self:
    await self.client.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    await self.client.__aexit__(exc_type, exc_value, traceback)

  def validated(
    self, reply: Any, response_type: type[T] | UnionType | None, validate: bool | None
  ) -> T:
    """`reply` as `response_type`, or as it is when validation is off: by `validate`, else
    by the client's default."""
    if response_type is not None and (
      self.client.validate if validate is None else validate
    ):
      return validator(response_type).python(reply)  # type: ignore[arg-type]
    else:
      return reply
