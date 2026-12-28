"""Signing `express` orders and subaccount approvals, from the caller's own values.

It is local: no reply is read, and nothing is asked of GMX.
"""

from typing_extensions import Any
from dataclasses import dataclass, field
from datetime import datetime
import secrets

from eth_account.signers.local import LocalAccount

from typed_gmx.api.orders.txns.submit import SignedOrder
from typed_gmx.schemas import SubaccountApproval

from .chains import Deployment
from .exc import AuthError
from .message import (
  APPROVAL,
  APPROVAL_TYPES,
  BATCH_TYPES,
  ORDER_ACTION,
  RELAY,
  ZERO_BYTES32,
  Batch,
  Delegation,
  RelayFee,
  abi_hash,
  batch_message,
  batch_params,
  empty_approval,
  exact,
  relay_params,
  relay_router,
  sign_message,
)
from .types import timestamp_seconds
from .wire import dump_request, integers_as_strings


@dataclass(kw_only=True, frozen=True)
class Signing:
  """The part of the client that signs."""

  deployment: Deployment
  """The chain's id, hosts and contract addresses."""
  account: LocalAccount | None = field(default=None, repr=False)
  """The wallet, `None` for a public client."""

  @property
  def wallet(self) -> LocalAccount:
    """The wallet that signs.

    Raises:
      AuthError: The client is public.
    """
    if self.account is None:
      raise AuthError('A public client has no wallet: build it with `private_key`')
    return self.account

  @property
  def address(self) -> str:
    """The wallet's address; raises `AuthError` when the client is public."""
    return self.wallet.address

  def sign(
    self,
    batch: Batch,
    *,
    fee: RelayFee,
    oracle_tokens: list[str],
    delayed: bool,
    request_id: str | None = None,
    deadline: datetime | None = None,
    nonce: int | None = None,
    delegation: Delegation | None = None,
  ) -> SignedOrder:
    """Sign an `express` batch of orders, edits and cancels, for `submit`. Sends nothing.

    It signs exactly the numbers you pass, and checks none of them against the market: a
    price, fee or minimum output that is too generous is signed as it is. What
    `api.orders.txns.prepare` returns is GMX's quote: take what you need from it, and bound
    its price, fees and minimum output yourself first.

    Only the `dataList` of a new order is completed: with the request id, in place of any
    that is there, and with GMX's own `express` marker.

    A `classic` order needs no signature: `contracts.exchange_router.multicall` builds its
    transaction.

    Args:
      batch: The orders, as the contracts take them: prices are in contract format.
      fee: What the account pays the relay. It has to cover every execution fee in `batch`.
      oracle_tokens: Addresses of the tokens whose prices the swap of the fee needs: the
        fee's token, the wrapped native token, and each swap market's index token and the
        token that comes out of it, without repeats.
      delayed: Whether `batch` edits or cancels limit, stop, take-profit or TWAP orders.
        Such a change goes to another contract and takes effect a few seconds later, and
        cannot share a batch with changes to market orders. MegaETH has no delay.
      request_id: Identifies the order in `submit` and `status`, 32 hex digits. Defaults to
        a new one: read it from the result before submitting, to follow the order even if
        the reply is lost. For an edit or a cancel pass the quote's `requestId`: `status`
        reports the outcome of a change only for an id that GMX prepared.
      deadline: Until when GMX can execute the signature. Defaults to an hour from now.
      nonce: Tells apart two equal batches, since each signature counts once. Defaults to a
        random one.
      delegation: The account to sign for, when this wallet is its subaccount. Its
        `approval` goes with its first new order only, never with a delayed edit or
        cancel. Defaults to the wallet's own account.

    Raises:
      BadRequest: `batch` is empty, or a value does not fit its type. Nothing was signed.
      LogicError: The chain has no contract for it: MegaETH delays no change.
      AuthError: The client is public.
    """
    wallet, chain = self.wallet, self.deployment
    if request_id is None:
      request_id = secrets.token_hex(16)
    values = batch_message(batch, request_id)
    relay = relay_params(
      chain, fee=fee, oracle_tokens=oracle_tokens, deadline=deadline, nonce=nonce
    )
    data: dict[str, Any] = {
      'batchParams': batch_params(values, delayed=delayed),
      'relayParams': integers_as_strings(relay),
    }
    account, approved = wallet.address, ZERO_BYTES32
    if delegation is not None:
      delegated = dump_request(delegation, Delegation)
      account = exact('address account', delegated)
      approval = delegated.get('approval') or empty_approval(
        wallet.address, chain_id=chain.chain_id
      )
      approved = abi_hash(
        f'({APPROVAL}, bytes signature) approval', {'approval': approval}
      )
      data['subaccountApproval'] = integers_as_strings(approval)
    message = {
      'account': account,
      **values,
      'relayParams': abi_hash(RELAY, relay),
      'subaccountApproval': approved,
    }
    router = relay_router(chain, delayed=delayed, subaccount=delegation is not None)
    return {
      'mode': 'express',
      'requestId': request_id,
      'from': account,
      'signature': sign_message(
        wallet, message, types=BATCH_TYPES, chain_id=chain.chain_id, contract=router
      ),
      'eip712Data': data,
    }

  def sign_approval(
    self,
    subaccount: str,
    *,
    should_add: bool,
    expires_at: datetime,
    max_allowed_count: int,
    nonce: int,
    revocation_counter: int,
  ) -> SubaccountApproval:
    """Let another wallet trade for this account. Sends nothing: the approval goes along with
    the subaccount's first new order, in the `delegation` of `sign`. A delayed edit or cancel
    cannot carry it. The contracts take it once: leave it out after that.

    Args:
      subaccount: Address of the wallet.
      should_add: Whether to add it to the account's subaccounts. False when it is there.
      expires_at: When the approval ends, and until when it can first be used.
      max_allowed_count: Actions it may do in total, those already done included.
      nonce: The account's next approval nonce, from `api.subaccounts.status`.
      revocation_counter: The account's revocation counter, from GMX.

    Raises:
      BadRequest: A value does not fit its type. Nothing was signed.
      AuthError: The client is public.
    """
    wallet, chain = self.wallet, self.deployment
    expires = timestamp_seconds.dump(expires_at)
    values = exact(
      APPROVAL,
      {
        'subaccount': subaccount,
        'shouldAdd': should_add,
        'expiresAt': expires,
        'maxAllowedCount': max_allowed_count,
        'actionType': ORDER_ACTION,
        'nonce': nonce,
        'desChainId': chain.chain_id,
        'deadline': expires,
        'integrationId': ZERO_BYTES32,
        'revocationCounter': revocation_counter,
        'eip6492SignatureWrapperHash': ZERO_BYTES32,
      },
    )
    message = {'account': wallet.address, **values}
    router = relay_router(chain, delayed=False, subaccount=True)
    values['signature'] = sign_message(
      wallet, message, types=APPROVAL_TYPES, chain_id=chain.chain_id, contract=router
    )
    return values
