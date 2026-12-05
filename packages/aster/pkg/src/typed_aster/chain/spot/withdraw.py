"""EVM withdrawal: in one call, or signed now and sent later.

Hand-written rather than generated: the call is split into `sign_withdraw`, which
returns a persistable `SignedWithdrawal`, and `send_signed`.
"""

from typed_core.decimals import PlainDecimal
from typing_extensions import Literal, NotRequired, TypedDict
from typed_aster.core.endpoint.withdraw import WithdrawEndpoint
from typed_aster.core.withdrawal import SignedWithdrawal
from typed_aster.schemas import Withdrawal


class Request(TypedDict):
  asset: str
  """Asset name, e.g. `USDT`."""
  chainId: int
  """Chain id of the chain the asset belongs to."""
  signatureChainId: NotRequired[int]
  """Chain id of the EIP-712 signing domain; `chainId` when omitted."""
  amount: PlainDecimal | str
  """Withdrawal amount."""
  fee: PlainDecimal | str
  """Withdrawal fee (see `wallet.estimate_withdraw_fee`)."""
  receiver: str
  """Recipient on-chain address."""
  signatureType: NotRequired[Literal['EOA', 'SafeWallet']]
  """Signature type; `SafeWallet` for a Safe wallet account, which may send several comma-separated signatures. Default `EOA`."""


class Withdraw(WithdrawEndpoint):
  """Withdraw from the spot account to an EVM address. The main wallet signs the EIP-712 withdraw `Action` (`userNonce`, `userSignature`); the call itself is agent-signed."""

  withdraw_path = 'spot/user-withdraw'

  def sign_withdraw(
    self,
    *,
    asset: str,
    chain_id: int,
    signature_chain_id: int | None = None,
    amount: PlainDecimal | str,
    fee: PlainDecimal | str,
    receiver: str,
    signature_type: Literal['EOA', 'SafeWallet'] | None = None,
  ) -> SignedWithdrawal:
    """Sign a withdrawal with the main wallet, without sending it: pass the result to `send_signed`.

    Nothing is sent. The result holds no secret and can be persisted with `dataclasses.asdict`; `user_nonce` identifies it before it is sent.

    Args:
      asset: Asset name, e.g. `USDT`.
      chain_id: Chain id of the chain the asset belongs to.
      signature_chain_id: Chain id of the EIP-712 signing domain; `chainId` when omitted.
      amount: Withdrawal amount.
      fee: Withdrawal fee (see `wallet.estimate_withdraw_fee`).
      receiver: Recipient on-chain address.
      signature_type: Signature type; `SafeWallet` for a Safe wallet account, which may send several comma-separated signatures. Default `EOA`.

    Returns:
      The signed withdrawal.

    Raises:
      AuthError: The client has no main wallet.

    References:
      - [Official docs](https://asterdex.github.io/aster-api-website/aster-chain/endpoints/#user-withdraw-withdraw_1)
    """
    request: Request = Request(
      asset=asset, chainId=chain_id, amount=amount, fee=fee, receiver=receiver
    )
    if signature_chain_id is not None:
      request['signatureChainId'] = signature_chain_id
    if signature_type is not None:
      request['signatureType'] = signature_type
    return self.sign_request(request, request_type=Request)

  async def withdraw(
    self,
    *,
    asset: str,
    chain_id: int,
    signature_chain_id: int | None = None,
    amount: PlainDecimal | str,
    fee: PlainDecimal | str,
    receiver: str,
    signature_type: Literal['EOA', 'SafeWallet'] | None = None,
    validate: bool | None = None,
  ) -> Withdrawal:
    """Withdraw from the spot account to an EVM address. The main wallet signs the EIP-712 withdraw `Action` (`userNonce`, `userSignature`); the call itself is agent-signed.

    Signs (`sign_withdraw`) and sends (`send_signed`) in one call.

    Args:
      asset: Asset name, e.g. `USDT`.
      chain_id: Chain id of the chain the asset belongs to.
      signature_chain_id: Chain id of the EIP-712 signing domain; `chainId` when omitted.
      amount: Withdrawal amount.
      fee: Withdrawal fee (see `wallet.estimate_withdraw_fee`).
      receiver: Recipient on-chain address.
      signature_type: Signature type; `SafeWallet` for a Safe wallet account, which may send several comma-separated signatures. Default `EOA`.
      validate: Override this call's response validation; falls back to the client-level default when omitted.

    References:
      - [Official docs](https://asterdex.github.io/aster-api-website/aster-chain/endpoints/#user-withdraw-withdraw_1)
    """
    signed = self.sign_withdraw(
      asset=asset,
      chain_id=chain_id,
      signature_chain_id=signature_chain_id,
      amount=amount,
      fee=fee,
      receiver=receiver,
      signature_type=signature_type,
    )
    return await self.send_signed(signed, validate=validate)
