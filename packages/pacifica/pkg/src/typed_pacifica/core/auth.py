"""Credentials, and the signed body every private call sends."""

from typing_extensions import Any, Mapping, Sequence
from dataclasses import dataclass
import json
import os
import re

from .exc import AuthError
from .networks import NetworkProfile
from .signing import Signature, Signer, parse_key
from .types import timestamp_millis

EXPIRY_WINDOW = 30_000
"""How long a signed request stays valid, in milliseconds: Pacifica's own default."""

EVM_ADDRESS = re.compile(r'0x[0-9a-fA-F]{40}')

BATCH_OPERATIONS: Mapping[str, str] = {
  'Create': 'create_order',
  'CreateMarket': 'create_market_order',
  'Cancel': 'cancel_order',
  'Edit': 'edit_order',
  'SetPositionTpsl': 'set_position_tpsl',
  'CancelStopOrder': 'cancel_stop_order',
}
"""The operation type each batch action is signed as, by the action's `type`."""


def normalize_address(value: Any) -> Any:
  """Lowercase every EVM address in `value`, at any depth, as Pacifica does before it
  checks a signature.
  """
  if isinstance(value, str) and EVM_ADDRESS.fullmatch(value):
    return value.lower()
  elif isinstance(value, Mapping):
    return {key: normalize_address(item) for key, item in value.items()}
  elif isinstance(value, list):
    return [normalize_address(item) for item in value]
  else:
    return value


def sign_operation(
  signer: Signer,
  operation: str,
  data: Mapping[str, Any],
  *,
  subject: str,
  timestamp: int,
) -> Signature:
  """Sign one operation.

  Args:
    signer: The key that signs.
    operation: The operation type, e.g. `create_order`.
    data: The operation's fields.
    subject: The account the operation acts for.
    timestamp: Signing time, in epoch milliseconds.
  """
  message = {
    'timestamp': timestamp,
    'expiry_window': EXPIRY_WINDOW,
    'type': operation,
    'data': data,
  }
  text = json.dumps(message, sort_keys=True, separators=(',', ':'), ensure_ascii=False)
  return signer.sign(text, subject=subject)


@dataclass(frozen=True)
class Credentials:
  """The account a client acts for, and the key that signs for it."""

  account: str | None = None
  """The account's address; `None` for a public client."""
  signer: Signer | None = None
  """The account's own key, or one of its agent keys; `None` for a read-only client."""

  def require_account(self) -> str:
    """The account's address.

    Raises:
      AuthError: The client is public.
    """
    if self.account is None:
      raise AuthError('This call needs an account: build the client with one.')
    return self.account

  def require_signer(self) -> Signer:
    """The signing key.

    Raises:
      AuthError: The client is public or read-only.
    """
    if self.signer is None:
      raise AuthError('This call is signed: build the client with `private_key`.')
    return self.signer

  def with_account(self, values: Mapping[str, Any]) -> Mapping[str, Any]:
    """`values` with `account` defaulted to the client's own.

    Raises:
      AuthError: No `account` was given and the client is public.
    """
    if 'account' in values:
      return values
    else:
      return {'account': self.require_account(), **values}

  def sign(
    self, operation: str, values: Mapping[str, Any], *, unsigned: Sequence[str] = ()
  ) -> dict[str, Any]:
    """The request body of a signed call.

    Args:
      operation: The operation type, or one of the two that carry several signatures:
        `batch_orders` and `subaccount`.
      values: The call's fields.
      unsigned: Fields to send outside the signature.

    Raises:
      AuthError: The client is public or read-only.
    """
    if operation == 'batch_orders':
      return self.sign_batch(values['actions'])
    elif operation == 'subaccount':
      return self.sign_subaccount(values['subaccount_private_key'])
    else:
      signed = {key: value for key, value in values.items() if key not in unsigned}
      outside = {key: value for key, value in values.items() if key in unsigned}
      return {**self.sign_one(operation, signed), **outside}

  def sign_one(self, operation: str, data: Mapping[str, Any]) -> dict[str, Any]:
    """`data` with the fields that authenticate it as `operation`."""
    signer = self.require_signer()
    account = self.require_account()
    data = normalize_address(data)
    timestamp = timestamp_millis.now()
    signature = sign_operation(
      signer, operation, data, subject=account, timestamp=timestamp
    )
    agent = {'agent_wallet': signer.address} if signer.address != account else {}
    return {
      'account': account,
      **agent,
      'signature': signature,
      'timestamp': timestamp,
      'expiry_window': EXPIRY_WINDOW,
      **data,
    }

  def sign_batch(self, actions: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The body of a batch: each action is signed on its own, the batch is not."""
    return {
      'actions': [
        {
          'type': action['type'],
          'data': self.sign_one(BATCH_OPERATIONS[action['type']], action['data']),
        }
        for action in actions
      ]
    }

  def sign_subaccount(self, subaccount_private_key: str) -> dict[str, Any]:
    """The request body that links a subaccount: the subaccount signs the main account's
    address, then the main account signs that signature.

    Raises:
      AuthError: The client is read-only or uses an agent key, or the subaccount's key is
        malformed.
    """
    main = self.require_signer()
    account = self.require_account()
    if main.address != account:
      raise AuthError("Linking a subaccount needs the main account's own key")
    subaccount = parse_key(subaccount_private_key)
    timestamp = timestamp_millis.now()
    sub_signature = sign_operation(
      subaccount,
      'subaccount_initiate',
      {'account': account},
      subject=subaccount.address,
      timestamp=timestamp,
    )
    signed = sub_signature if isinstance(sub_signature, str) else sub_signature['value']
    main_signature = sign_operation(
      main,
      'subaccount_confirm',
      {'signature': signed},
      subject=account,
      timestamp=timestamp,
    )
    return {
      'main_account': account,
      'subaccount': subaccount.address,
      'main_signature': main_signature,
      'sub_signature': sub_signature,
      'timestamp': timestamp,
      'expiry_window': EXPIRY_WINDOW,
    }


def resolve_credentials(
  *, profile: NetworkProfile, account: str | None, private_key: str | None
) -> Credentials:
  """Resolve a client's credentials, from arguments first and the environment second
  (`PACIFICA_ACCOUNT`, `PACIFICA_PRIVATE_KEY`; `PACIFICA_TESTNET_*` on testnet). A key
  passed as an argument is never paired with an account from the environment.

  Args:
    profile: The network, which picks the environment prefix.
    account: The account's address. Defaults to the private key's own address.
    private_key: The account's own key, or one of its agent keys.

  Raises:
    AuthError: Neither an account nor a key was found, or the key is malformed.
  """
  prefix = profile.env_prefix
  if private_key is None:
    account = account or os.environ.get(f'{prefix}_ACCOUNT')
    private_key = os.environ.get(f'{prefix}_PRIVATE_KEY')
  signer = parse_key(private_key) if private_key else None
  if account:
    return Credentials(normalize_address(account), signer)
  elif signer is not None:
    return Credentials(signer.address, signer)
  else:
    raise AuthError(
      f'No credentials: pass `account` and `private_key`, set {prefix}_ACCOUNT and '
      f'{prefix}_PRIVATE_KEY, or build with `public=True`.'
    )
