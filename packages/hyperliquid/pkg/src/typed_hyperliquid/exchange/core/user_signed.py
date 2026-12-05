"""The EIP-712 types of Hyperliquid's user-signed actions, and how a request becomes one.

Hyperliquid verifies a user-signed action against a fixed EIP-712 struct per action type:
the primary type name, the field list and its order, and each field's type all have to
match exactly, or the signature recovers to some other address (the venue then answers
with an error about that unknown user, such as "Must deposit before performing actions").
None of this can be inferred from the request: the primary type is not the action type
(`withdraw3` signs as `HyperliquidTransaction:Withdraw`), field order differs from the
wire order (`tokenDelegate`), some fields are `address`/`bytes`/`uint32`, and three actions
sign a `time` field instead of `nonce`. So every type is declared here, copied from the
official Python SDK (`hyperliquid/utils/signing.py`) and, for the actions that SDK does not
cover (`cDeposit`, `cWithdraw`, `sendToEvmWithData`), from the TypeScript SDK
(`nktkas/hyperliquid`).
"""

from typing_extensions import Any, Literal, MutableMapping
from dataclasses import dataclass

from typed_core.exceptions import LogicError


@dataclass(frozen=True)
class UserSignedType:
  """The EIP-712 struct one user-signed action is signed as."""

  primary_type: str
  """EIP-712 primary type, e.g. `HyperliquidTransaction:Withdraw`."""
  fields: tuple[tuple[str, str], ...]
  """`(name, type)` of every signed field after `hyperliquidChain`, in signing order."""
  nonce_field: Literal['nonce', 'time'] = 'nonce'
  """The action field carrying the envelope nonce: `time` for `usdSend`, `spotSend` and
  `withdraw3`, `nonce` for the rest."""

  def payload_types(self) -> list[dict[str, str]]:
    """The EIP-712 field list, `hyperliquidChain` first."""
    return [
      {'name': 'hyperliquidChain', 'type': 'string'},
      *({'name': name, 'type': type} for name, type in self.fields),
    ]


USER_SIGNED_TYPES: dict[str, UserSignedType] = {
  'usdSend': UserSignedType(
    'HyperliquidTransaction:UsdSend',
    (('destination', 'string'), ('amount', 'string'), ('time', 'uint64')),
    nonce_field='time',
  ),
  'spotSend': UserSignedType(
    'HyperliquidTransaction:SpotSend',
    (('destination', 'string'), ('token', 'string'), ('amount', 'string'), ('time', 'uint64')),
    nonce_field='time',
  ),
  'withdraw3': UserSignedType(
    'HyperliquidTransaction:Withdraw',
    (('destination', 'string'), ('amount', 'string'), ('time', 'uint64')),
    nonce_field='time',
  ),
  'usdClassTransfer': UserSignedType(
    'HyperliquidTransaction:UsdClassTransfer',
    (('amount', 'string'), ('toPerp', 'bool'), ('nonce', 'uint64')),
  ),
  'sendAsset': UserSignedType(
    'HyperliquidTransaction:SendAsset',
    (
      ('destination', 'string'),
      ('sourceDex', 'string'),
      ('destinationDex', 'string'),
      ('token', 'string'),
      ('amount', 'string'),
      ('fromSubAccount', 'string'),
      ('nonce', 'uint64'),
    ),
  ),
  'sendToEvmWithData': UserSignedType(
    'HyperliquidTransaction:SendToEvmWithData',
    (
      ('token', 'string'),
      ('amount', 'string'),
      ('sourceDex', 'string'),
      ('destinationRecipient', 'string'),
      ('addressEncoding', 'string'),
      ('destinationChainId', 'uint32'),
      ('gasLimit', 'uint64'),
      ('data', 'bytes'),
      ('nonce', 'uint64'),
    ),
  ),
  'cDeposit': UserSignedType(
    'HyperliquidTransaction:CDeposit', (('wei', 'uint64'), ('nonce', 'uint64')),
  ),
  'cWithdraw': UserSignedType(
    'HyperliquidTransaction:CWithdraw', (('wei', 'uint64'), ('nonce', 'uint64')),
  ),
  'tokenDelegate': UserSignedType(
    'HyperliquidTransaction:TokenDelegate',
    (('validator', 'address'), ('wei', 'uint64'), ('isUndelegate', 'bool'), ('nonce', 'uint64')),
  ),
  'approveAgent': UserSignedType(
    'HyperliquidTransaction:ApproveAgent',
    (('agentAddress', 'address'), ('agentName', 'string'), ('nonce', 'uint64')),
  ),
  'approveBuilderFee': UserSignedType(
    'HyperliquidTransaction:ApproveBuilderFee',
    (('maxFeeRate', 'string'), ('builder', 'address'), ('nonce', 'uint64')),
  ),
  'userDexAbstraction': UserSignedType(
    'HyperliquidTransaction:UserDexAbstraction',
    (('user', 'address'), ('enabled', 'bool'), ('nonce', 'uint64')),
  ),
  'userSetAbstraction': UserSignedType(
    'HyperliquidTransaction:UserSetAbstraction',
    (('user', 'address'), ('abstraction', 'string'), ('nonce', 'uint64')),
  ),
}
"""Every user-signed action this client sends, by wire action type."""


def user_signed_type(action_type: str) -> UserSignedType:
  """The declared EIP-712 struct of `action_type`.

  Raises:
    LogicError: The action has no declared struct; signing it by guesswork would produce
      a signature the venue attributes to another address.
  """
  try:
    return USER_SIGNED_TYPES[action_type]
  except KeyError:
    raise LogicError(f'No EIP-712 type is declared for user-signed action {action_type!r}') from None


def prepare_user_signed(
  action_type: str, values: MutableMapping[str, Any], *, now: int,
) -> tuple[UserSignedType, int, frozenset[str]]:
  """Turn a user-signed request's dumped fields into the action's own fields, in place.

  Resolves the envelope nonce and writes it into the action's nonce field (`time` or
  `nonce`), folds `usdClassTransfer`'s `subaccount` into its amount, and gives an omitted
  `approveAgent` name the empty string it is signed as.

  Args:
    action_type: The wire action type.
    values: The dumped request fields, without the envelope-only ones.
    now: The current time in epoch milliseconds, the nonce when the caller gave none.

  Returns:
    The action's struct, the envelope nonce, and the fields that are signed but left out
    of the wire action.

  Raises:
    ValueError: Both `time` and `nonce` were given, with different values.
  """
  spec = user_signed_type(action_type)
  nonce = values.pop('nonce', None)
  if spec.nonce_field == 'time':
    time = values.pop('time', None)
    if time is not None and nonce is not None and time != nonce:
      raise ValueError(f'{action_type}: `time` ({time}) and `nonce` ({nonce}) must be equal')
    nonce = time if time is not None else nonce
  if nonce is None:
    nonce = now
  values[spec.nonce_field] = nonce

  unsent: set[str] = set()
  if action_type == 'usdClassTransfer':
    subaccount = values.pop('subaccount', None)
    if subaccount:
      values['amount'] = f"{values['amount']} subaccount:{subaccount}"
  if action_type == 'approveAgent' and values.get('agentName') is None:
    values['agentName'] = ''
    unsent.add('agentName')
  return spec, nonce, frozenset(unsent)
