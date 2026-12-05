"""Signing an exchange action without sending it.

`sign_action` builds and signs the `{action, nonce, signature, vaultAddress, expiresAfter}`
envelope `POST /exchange` takes; `ExchangeCore.request` sends what it returns. Keeping the two
apart lets a caller sign a withdrawal, store the exact signed envelope, and send it later
(`ExchangeCore.sign_withdraw3` / `ExchangeCore.send_signed`).
"""

from typing_extensions import Any, Literal, Mapping, TypedDict
from dataclasses import dataclass

from eth_account.signers.local import LocalAccount

from typed_hyperliquid.core.types import timestamp_millis

from .auth import sign_l1_action, sign_user_signed_action, stringify_decimals
from .user_signed import prepare_user_signed


class DefaultResult(TypedDict):
  """The reply to every user-signed action (withdrawals, transfers, approvals)."""

  type: Literal['default']
  """Hyperliquid's generic success marker."""


@dataclass(frozen=True, kw_only=True)
class SignedAction:
  """One signed exchange action, ready to send as is.

  Every field is plain JSON, so `SignedAction(**json.loads(json.dumps(asdict(signed))))`
  is the same signed action. Sending it twice cannot execute it twice: Hyperliquid accepts
  each nonce of a signer once.
  """

  action: dict[str, Any]
  """The wire action, exactly as signed and sent."""
  nonce: int
  """The envelope nonce, in epoch milliseconds. With the signer's address it identifies
  the action: a withdrawal's ledger entry (`info.user_non_funding_ledger_updates`) carries
  the same nonce."""
  signature: dict[str, Any]
  """The signature, `{r, s, v}`."""
  vault_address: str | None = None
  """`vaultAddress` of the envelope: the vault or subaccount an L1 action trades for."""
  expires_after: int | None = None
  """`expiresAfter` of the envelope: epoch milliseconds after which the venue rejects it."""

  def body(self) -> dict[str, Any]:
    """The `POST /exchange` body."""
    return {
      'action': self.action,
      'nonce': self.nonce,
      'signature': self.signature,
      'vaultAddress': self.vault_address,
      'expiresAfter': self.expires_after,
    }


def build_action(path: str, values: Mapping[str, Any]) -> dict[str, Any]:
  """Build the wire `action` object: `{"type": <first dotted segment>, ...fields}` for a
  flat action, or nested under each further dotted segment for a sub-action
  (`docs/spec/authoring.md` rule 0's worked nested/positional cases). A sub-action whose
  every dumped field collapses to exactly one entry is unwrapped -- sent as that single
  value directly, not wrapped in an enclosing object (Hyperliquid's `perpDeploy.disableDex`
  -- `{"disableDex": "<dex>"}` -- is the worked example): true for every real endpoint
  this shape covers today, since none of them also declares a second, merely-omitted
  optional field alongside the lone required one.

  Args:
    path: The endpoint's wire `type`/nested-path identifier (`RpcEndpointSpec.path`).
    values: The dumped, flat request fields -- envelope-only keys
      (`vaultAddress`/`expiresAfter`, except when `meta.get('envelope_overlap')`) already
      excluded by the caller.
  """
  chain = path.split('.')
  if len(chain) == 1:
    return {'type': chain[0], **values}
  nest = chain[1:]
  inner: Any = next(iter(values.values())) if len(values) == 1 else dict(values)
  for key in reversed(nest[1:]):
    inner = {key: inner}
  return {'type': chain[0], nest[0]: inner}


def sign_action(
  values: dict[str, Any],
  *,
  path: str,
  meta: Mapping[str, Any],
  wallet: LocalAccount,
  mainnet: bool,
) -> SignedAction:
  """Sign one exchange action from its dumped request fields.

  Args:
    values: The dumped request fields; consumed.
    path: The wire action type, dotted for a nested sub-action.
    meta: The endpoint's `Meta`: signing scheme, `envelope_overlap`, `action_nonce`.
    wallet: The signer.
    mainnet: Sign for mainnet when true, testnet when false.
  """
  if meta.get('envelope_overlap', False):
    vault_address = values.get('vaultAddress')
    expires_after = values.get('expiresAfter')
  else:
    vault_address = values.pop('vaultAddress', None)
    expires_after = values.pop('expiresAfter', None)

  if meta.get('scheme', 'l1') == 'l1':
    caller_nonce = values.pop('nonce', None) if meta.get('action_nonce', False) else None
    nonce = caller_nonce if caller_nonce is not None else timestamp_millis.now()
    if meta.get('action_nonce', False):
      values['nonce'] = nonce
    action = stringify_decimals(build_action(path, values))
    signature = sign_l1_action(
      action, wallet=wallet, vault_address=vault_address,
      nonce=nonce, expires_after=expires_after, mainnet=mainnet,
    )
    return SignedAction(
      action=action, nonce=nonce, signature=signature,
      vault_address=vault_address, expires_after=expires_after,
    )

  eip712, nonce, unsent = prepare_user_signed(path, values, now=timestamp_millis.now())
  action = stringify_decimals(build_action(path, values))
  wire_action, signature = sign_user_signed_action(
    action, wallet=wallet, payload_types=eip712.payload_types(),
    primary_type=eip712.primary_type, mainnet=mainnet,
  )
  for key in unsent:
    del wire_action[key]
  return SignedAction(action=wire_action, nonce=nonce, signature=signature)
