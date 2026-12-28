"""What a Solana node answers, as far as it is read here."""

from typing_extensions import Any, NotRequired, TypeVar

from typed_core.validation import TypedDict, validator

from .exc import ValidationError

T = TypeVar('T')


class Blockhash(TypedDict):
  """A recent block, which a transaction must name."""

  blockhash: str
  lastValidBlockHeight: int


class LatestBlockhash(TypedDict):
  """The reply of `getLatestBlockhash`."""

  value: Blockhash


class SimulationResult(TypedDict):
  """What a simulated transaction did."""

  err: Any
  logs: list[str] | None
  unitsConsumed: NotRequired[int | None]
  returnData: NotRequired[Any]


class Simulation(TypedDict):
  """The reply of `simulateTransaction`."""

  value: SimulationResult


class Context(TypedDict):
  """The block a node answered from."""

  slot: int


class SignatureStatuses(TypedDict):
  """The reply of `getSignatureStatuses`."""

  context: Context
  value: list[dict[str, Any] | None]


class EpochInfo(TypedDict):
  """The reply of `getEpochInfo`."""

  absoluteSlot: int
  blockHeight: int


class CompiledInstruction(TypedDict):
  """An instruction, its accounts replaced by positions."""

  programIdIndex: int
  data: str


class InnerInstructions(TypedDict):
  """The instructions that one instruction ran."""

  index: int
  instructions: list[CompiledInstruction]


class LoadedAddresses(TypedDict):
  """The accounts a transaction took from lookup tables."""

  writable: list[str]
  readonly: list[str]


class TransactionMeta(TypedDict):
  """What a landed transaction did."""

  err: Any
  logMessages: list[str] | None
  innerInstructions: list[InnerInstructions] | None
  loadedAddresses: NotRequired[LoadedAddresses]


class LandedMessage(TypedDict):
  """What a landed transaction asked for."""

  accountKeys: list[str]
  instructions: list[CompiledInstruction]


class LandedContent(TypedDict):
  """A landed transaction."""

  message: LandedMessage


class LandedTransaction(TypedDict):
  """The reply of `getTransaction`."""

  slot: int
  transaction: LandedContent
  meta: TransactionMeta


def read(Type: type[T], value: object) -> T:
  """Validate a node's reply, without quoting it: it may repeat the node's URL."""
  try:
    return validator(Type).python(value)
  except ValidationError:
    raise ValidationError(f'The node answered with no {Type.__name__}') from None
