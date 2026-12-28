"""Signing and sending transactions to Phoenix, through the user's own Solana node."""

from typing_extensions import TYPE_CHECKING, ReadOnly, Sequence, overload
from dataclasses import dataclass, field
from base64 import b64decode, b64encode

from typed_core.validation import TypedDict

from .event_log import decode_events
from .events import Event
from .exc import (
  ApiError,
  AuthError,
  LogicError,
  NetworkError,
  RateLimited,
  ValidationError,
)
from .instructions import COMPUTE_BUDGET, ETERNAL, Instruction, instruction, u32, u64
from .node import Node
from .program_errors import TransactionError, transaction_error
from .replies import (
  EpochInfo,
  LandedTransaction,
  LatestBlockhash,
  SignatureStatuses,
  Simulation,
  SimulationResult,
  read,
)

if TYPE_CHECKING:
  from solders.keypair import Keypair

MAX_COMPUTE_UNITS = 1_400_000
"""The most a transaction may use."""

MAX_SIZE = 1232
"""The most bytes a transaction may have, signatures included."""

REFUSED = (-32002, -32003, -32602)
"""JSON-RPC codes of a transaction the node did not pass on: it failed its simulation, its
signature or its format."""


@dataclass(frozen=True, kw_only=True)
class SignedTransaction:
  """A signed transaction. Sending it twice cannot execute it twice."""

  raw: str
  """The signed bytes, in base64."""
  signature: str
  """What identifies it, known before it is sent."""
  last_valid_block_height: int
  """The last block that can include it."""


class UnsignedTransaction(TypedDict):
  """A transaction the API built, still to sign."""

  transaction: ReadOnly[str]
  """In base64."""
  lastValidBlockHeight: ReadOnly[int]


@dataclass(frozen=True, kw_only=True)
class Receipt:
  """How a transaction ended."""

  slot: int
  error: TransactionError | None
  """Why it failed, or `None`."""
  events: tuple[tuple[Event, ...], ...]
  """What the exchange did, for each instruction signed. Empty if it failed."""


ALPHABET = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'


def base58_decode(value: str) -> bytes:
  """The bytes of a base58 string.

  Raises:
    ValidationError: It is not base58.
  """
  number = 0
  for char in value:
    digit = ALPHABET.find(char)
    if digit < 0:
      raise ValidationError('The node answered with no base58')
    number = number * 58 + digit
  zeros = len(value) - len(value.lstrip('1'))
  return b'\0' * zeros + number.to_bytes((number.bit_length() + 7) // 8, 'big')


def compile_transaction(
  instructions: Sequence[Instruction], *, payer: str, blockhash: str
) -> bytes:
  """The bytes of a transaction, with room for its signatures.

  Raises:
    LogicError: It is over the size Solana accepts.
  """
  from solders.hash import Hash
  from solders.instruction import AccountMeta, Instruction as SolanaInstruction
  from solders.message import Message
  from solders.pubkey import Pubkey
  from solders.signature import Signature
  from solders.transaction import VersionedTransaction

  compiled = [
    SolanaInstruction(
      Pubkey.from_string(item['programId']),
      bytes(item['data']),
      [
        AccountMeta(
          Pubkey.from_string(key['pubkey']), key['isSigner'], key['isWritable']
        )
        for key in item['keys']
      ],
    )
    for item in instructions
  ]
  message = Message.new_with_blockhash(
    compiled, Pubkey.from_string(payer), Hash.from_string(blockhash)
  )
  unsigned = [Signature.default()] * message.header.num_required_signatures
  raw = bytes(VersionedTransaction.populate(message, unsigned))
  if len(raw) > MAX_SIZE:
    raise LogicError(
      f'The transaction has {len(raw)} bytes, over the {MAX_SIZE} Solana accepts: split it'
    )
  return raw


def sign_bytes(
  raw: bytes, key: 'Keypair', *, partial: bool = False
) -> tuple[bytes, str]:
  """Add a key's signature to a transaction, and return it with its first signature.

  Args:
    partial: Whether other signatures may be missing.

  Raises:
    AuthError: The transaction is not for the key, or another signature is missing.
  """
  from solders.message import to_bytes_versioned
  from solders.signature import Signature
  from solders.transaction import VersionedTransaction

  transaction = VersionedTransaction.from_bytes(raw)
  message, signatures = transaction.message, transaction.signatures
  signers = message.account_keys[: message.header.num_required_signatures]
  if key.pubkey() not in signers:
    raise AuthError(f'The transaction is not for {key.pubkey()} to sign')
  for index, address in enumerate(signers):
    if address == key.pubkey():
      signatures[index] = key.sign_message(to_bytes_versioned(message))
    elif signatures[index] == Signature.default() and not partial:
      raise AuthError(f'The transaction needs the signature of {address}')
  signed = VersionedTransaction.populate(message, signatures)
  return bytes(signed), str(signatures[0])


async def simulate(node: Node, raw: bytes) -> SimulationResult:
  """Run a transaction on the node without sending it; it need not be signed.

  Raises:
    ApiError: It would fail; `code` is the program error's name.
  """
  config = {
    'encoding': 'base64',
    'commitment': 'confirmed',
    'sigVerify': False,
    'replaceRecentBlockhash': True,
  }
  reply = await node.call('simulateTransaction', b64encode(raw).decode(), config)
  result = read(Simulation, reply)['value']
  if result['err'] is not None:
    failure = transaction_error(result['err'], result['logs'] or [])
    raise ApiError(f'The transaction would fail: {failure}', code=failure.code)
  return result


@dataclass(kw_only=True)
class Transactions:
  """Signs transactions with the client's key, sends them and tells how they ended."""

  key: 'Keypair | None' = field(default=None, repr=False)
  node: Node
  _sent: list[tuple[str, int]] = field(default_factory=list, init=False, repr=False)
  """The signature and last valid block of each sending that may have got through."""

  @overload
  async def sign(
    self,
    transaction: Instruction | Sequence[Instruction],
    *,
    compute_unit_limit: int | None = None,
    compute_unit_price: int | None = None,
    partial: bool = False,
  ) -> SignedTransaction: ...
  @overload
  async def sign(self, transaction: UnsignedTransaction) -> SignedTransaction: ...
  async def sign(
    self,
    transaction: Instruction | Sequence[Instruction] | UnsignedTransaction,
    *,
    compute_unit_limit: int | None = None,
    compute_unit_price: int | None = None,
    partial: bool = False,
  ) -> SignedTransaction:
    """Sign a transaction with the client's key, without sending it.

    What it does is not checked. An unsigned transaction that the API built, as for a
    collateral swap, can hold anything: sign one only with a wallet that holds no more than it
    trades with. Sign again only when `expired` says that the last one can no longer land, or
    both may execute.

    The same instructions signed again before the node has a new blockhash are the same
    transaction, and run once. For two equal orders, give each its own `client_id`, or put
    both in one transaction.

    Args:
      transaction: What `contract` or the API's own builders built, one instruction or several
        in the order to run; or the unsigned transaction of a collateral swap.
      compute_unit_limit: The most compute units it may use. By default the node runs it
        first, and a quarter more than it used is allowed; one that would fail is not signed.
      compute_unit_price: The priority fee, in millionths of a lamport per compute unit.
      partial: Sign even if another signature is then missing, as Phoenix's own is when a
        wallet registers. By default that is refused.

    Raises:
      AuthError: The client has no key, or the transaction needs another signature.
      LogicError: The client has no valid `rpc_url`; or a compute unit limit or price was
        given for an unsigned transaction, which has its own; or there are no instructions,
        or too many for one transaction.
      ApiError: The node refused a read, or the transaction would fail: then `code` is the
        program error, such as `MarginInsufficient`.
      NetworkError: The node could not be reached, or answered with a 5xx status.
      ValidationError: The node answered with something else.
    """
    key = self.key
    if key is None:
      raise AuthError('Signing needs a key: build the client with `private_key`.')
    if not isinstance(transaction, Sequence) and 'transaction' not in transaction:
      transaction = [transaction]
    if isinstance(transaction, Sequence):
      if not transaction:
        raise LogicError('There are no instructions to sign')
      latest = await self.node.call('getLatestBlockhash', {'commitment': 'confirmed'})
      block = read(LatestBlockhash, latest)['value']
      last_valid = block['lastValidBlockHeight']

      def compiled(units: int) -> bytes:
        """The transaction, allowed to use `units` compute units."""
        budget = [instruction(COMPUTE_BUDGET, [], b'\2' + u32(units))]
        if compute_unit_price is not None:
          budget.append(
            instruction(COMPUTE_BUDGET, [], b'\3' + u64(compute_unit_price))
          )
        return compile_transaction(
          # Last, so that the position of each instruction is the caller's.
          [*transaction, *budget],
          payer=str(key.pubkey()),
          blockhash=block['blockhash'],
        )

      if compute_unit_limit is None:
        draft = compiled(MAX_COMPUTE_UNITS)
        sign_bytes(draft, key, partial=partial)  # says if another signature is missing
        used = (await simulate(self.node, draft)).get('unitsConsumed')
        if used is None:
          raise ValidationError('The node did not say how many compute units it used')
        compute_unit_limit = min(used * 5 // 4 + 1000, MAX_COMPUTE_UNITS)
      raw = compiled(compute_unit_limit)
    elif partial or compute_unit_limit is not None or compute_unit_price is not None:
      raise LogicError(
        'An unsigned transaction has its own options, set when it was built'
      )
    else:
      raw = b64decode(transaction['transaction'])
      last_valid = transaction['lastValidBlockHeight']
      sign_bytes(raw, key)
      await simulate(self.node, raw)
    signed, signature = sign_bytes(raw, key, partial=partial)
    return SignedTransaction(
      raw=b64encode(signed).decode(),
      signature=signature,
      last_valid_block_height=last_valid,
    )

  async def send_signed(self, transaction: SignedTransaction) -> str:
    """Send a signed transaction and return its signature, without waiting for it to land.

    A node may drop it: until `receipt` finds it, the same signed transaction can be sent
    again, and cannot execute twice. A newly signed one can, unless this one has `expired`.

    Raises:
      LogicError: The client has no valid `rpc_url`.
      ApiError: The node refused it, and this client had not sent it before; `code` is the
        program error, such as `MarginInsufficient`. If another client may have sent it, as
        before a restart, it may still land.
      NetworkError: The outcome is unknown, unless `sent` is `False`: then this call sent
        nothing.
    """
    signature = transaction.signature
    sending = (signature, transaction.last_valid_block_height)
    # Noted before it leaves: a cancelled call does not come back to do it.
    oldest = transaction.last_valid_block_height - 1000
    self._sent = [*(item for item in self._sent if item[1] >= oldest), sending]
    config = {'encoding': 'base64', 'preflightCommitment': 'confirmed'}
    try:
      reply = await self.node.call('sendTransaction', transaction.raw, config)
    except LogicError:
      self._forget(sending)
      raise
    except NetworkError as error:
      if error.sent is False:
        self._forget(sending)
      raise
    except ApiError as error:
      if error.code == 'AlreadyProcessed':
        return signature
      # A program error, by its name, comes from the simulation that precedes the sending.
      refused = (
        isinstance(error, AuthError | RateLimited)
        or isinstance(error.code, str)
        or error.code in REFUSED
      )
      if refused:
        self._forget(sending)
        if all(item[0] != signature for item in self._sent):
          raise
      raise NetworkError(
        'Cannot tell whether the transaction will land', error
      ) from error
    except ValidationError as error:
      raise NetworkError('Cannot tell whether the node took it', error) from error
    if reply != signature:
      raise NetworkError(
        'The node did not answer with the signature of the transaction'
      )
    return signature

  def _forget(self, sending: tuple[str, int]):
    """Take back one sending, known not to have got through; others of the same transaction
    may have."""
    self._sent = [item for item in self._sent if item is not sending]

  async def receipt(self, transaction: SignedTransaction) -> Receipt | None:
    """How a transaction ended, or `None` when it has not landed. It may still land, unless
    it has `expired`.

    Raises:
      LogicError: The client has no valid `rpc_url`.
      ApiError: The node refused the read.
      NetworkError: The node could not be reached, or answered with a 5xx status.
      ValidationError: The node answered with something else.
    """
    config = {
      'encoding': 'json',
      'commitment': 'confirmed',
      'maxSupportedTransactionVersion': 1,
    }
    found = await self.node.call('getTransaction', transaction.signature, config)
    if found is not None:
      landed = read(LandedTransaction, found)
      meta = landed['meta']
      if meta['err'] is None:
        error, events = None, landed_events(landed)
      else:
        error = transaction_error(meta['err'], meta['logMessages'] or [])
        events = ()
      return Receipt(slot=landed['slot'], error=error, events=events)

  async def expired(self, transaction: SignedTransaction) -> bool:
    """Whether a transaction did not land and never can, so that a new one may replace it.

    `False` when it landed, still can, or the node is behind. Ask within a day: later, a node
    may have dropped the block it landed in.

    Raises:
      LogicError: The client has no valid `rpc_url`.
      ApiError: The node refused the read, or keeps no history.
      NetworkError: The node could not be reached, or answered with a 5xx status.
      ValidationError: The node answered with something else.
    """
    # The height first: what lands between both reads is then in the history.
    reply = await self.node.call('getEpochInfo', {'commitment': 'finalized'})
    finalized = read(EpochInfo, reply)
    if finalized['blockHeight'] <= transaction.last_valid_block_height:
      return False
    config = {'searchTransactionHistory': True}
    reply = await self.node.call(
      'getSignatureStatuses', [transaction.signature], config
    )
    statuses = read(SignatureStatuses, reply)
    # Behind one URL there can be several nodes, some of them behind.
    up_to_date = statuses['context']['slot'] >= finalized['absoluteSlot']
    return up_to_date and statuses['value'] == [None]


def landed_events(landed: LandedTransaction) -> tuple[tuple[Event, ...], ...]:
  """The events of each instruction of a transaction that succeeded."""
  message, meta = landed['transaction']['message'], landed['meta']
  if meta['innerInstructions'] is None:
    raise ValidationError('The node did not keep what the transaction did')
  loaded = meta.get('loadedAddresses', {'writable': [], 'readonly': []})
  accounts = [*message['accountKeys'], *loaded['writable'], *loaded['readonly']]
  logs: list[list[bytes]] = [[] for _ in message['instructions']]
  for group in meta['innerInstructions']:
    logs[group['index']] += [
      base58_decode(item['data'])
      for item in group['instructions']
      if accounts[item['programIdIndex']] == ETERNAL
    ]
  return tuple(tuple(decode_events(data)) for data in logs)
