"""EVM withdrawal: in one call, or signed now and sent later.

Hand-written rather than generated: the call is split into `sign_withdraw`, which
returns a persistable `SignedWithdrawal`, and `send_signed`.
"""

from typed_core.decimals import PlainDecimal
from typing_extensions import TypedDict
from typed_aster.core.endpoint.withdraw import WithdrawEndpoint
from typed_aster.core.withdrawal import SignedWithdrawal
from typed_aster.schemas import Withdrawal


class Request(TypedDict):
  """Withdrawal request."""

  chainId: str
  """Destination chain ID: `1` (ETH), `56` (BSC), `42161` (Arbitrum)."""
  asset: str
  """Asset."""
  amount: PlainDecimal | str
  """Amount, in token units."""
  fee: PlainDecimal | str
  """Withdrawal fee, in token units (see `estimate_withdraw_fee`)."""
  receiver: str
  """Receiving address; must be the current account's address."""


class Withdraw(WithdrawEndpoint):
  """Withdraw an asset to an EVM chain."""

  withdraw_path = 'aster/user-withdraw'

  def sign_withdraw(
    self,
    *,
    chain_id: str,
    asset: str,
    amount: PlainDecimal | str,
    fee: PlainDecimal | str,
    receiver: str,
  ) -> SignedWithdrawal:
    """Sign a withdrawal with the main wallet, without sending it: pass the result to `send_signed`.

    Nothing is sent. The result holds no secret and can be persisted with `dataclasses.asdict`; `user_nonce` identifies it before it is sent.

    Args:
      chain_id: Destination chain ID: `1` (ETH), `56` (BSC), `42161` (Arbitrum).
      asset: Asset.
      amount: Amount, in token units.
      fee: Withdrawal fee, in token units (see `estimate_withdraw_fee`).
      receiver: Receiving address; must be the current account's address.

    Returns:
      The signed withdrawal.

    Raises:
      AuthError: The client has no main wallet.

    References:
      - [Official docs](https://github.com/asterdex/api-docs/blob/master/V3(Recommended)/EN/aster-finance-prediction-api.md#withdraw-user_data)
    """
    request: Request = Request(
      chainId=chain_id, asset=asset, amount=amount, fee=fee, receiver=receiver
    )
    return self.sign_request(request, request_type=Request)

  async def withdraw(
    self,
    *,
    chain_id: str,
    asset: str,
    amount: PlainDecimal | str,
    fee: PlainDecimal | str,
    receiver: str,
    validate: bool | None = None,
  ) -> Withdrawal:
    """Withdraw an asset to an EVM chain.

    Signs (`sign_withdraw`) and sends (`send_signed`) in one call.

    Args:
      chain_id: Destination chain ID: `1` (ETH), `56` (BSC), `42161` (Arbitrum).
      asset: Asset.
      amount: Amount, in token units.
      fee: Withdrawal fee, in token units (see `estimate_withdraw_fee`).
      receiver: Receiving address; must be the current account's address.
      validate: Override this call's response validation; falls back to the client-level default when omitted.

    References:
      - [Official docs](https://github.com/asterdex/api-docs/blob/master/V3(Recommended)/EN/aster-finance-prediction-api.md#withdraw-user_data)
    """
    signed = self.sign_withdraw(
      chain_id=chain_id, asset=asset, amount=amount, fee=fee, receiver=receiver
    )
    return await self.send_signed(signed, validate=validate)
