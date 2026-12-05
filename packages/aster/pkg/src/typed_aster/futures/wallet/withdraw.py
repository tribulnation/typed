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
  amount: PlainDecimal | str
  """Withdrawal amount in token units."""
  chainId: int
  """Withdrawal chain id: `1` (ETH), `56` (BSC) or `42161` (Arbitrum)."""
  asset: str
  """Currency name, e.g. `USDT`."""
  fee: PlainDecimal | str
  """Withdrawal fee in token units (from the estimate-withdraw-fee API)."""
  receiver: str
  """Receiving address; for EVM, the same address the withdraw signature names."""


class Withdraw(WithdrawEndpoint):
  """Withdraw from the futures wallet to an EVM chain. The main wallet signs the EIP-712 withdraw `Action` (`userNonce`, `userSignature`); the call itself is agent-signed."""

  withdraw_path = 'aster/user-withdraw'

  def sign_withdraw(
    self,
    *,
    amount: PlainDecimal | str,
    chain_id: int,
    asset: str,
    fee: PlainDecimal | str,
    receiver: str,
  ) -> SignedWithdrawal:
    """Sign a withdrawal with the main wallet, without sending it: pass the result to `send_signed`.

    Nothing is sent. The result holds no secret and can be persisted with `dataclasses.asdict`; `user_nonce` identifies it before it is sent.

    Args:
      amount: Withdrawal amount in token units.
      chain_id: Withdrawal chain id: `1` (ETH), `56` (BSC) or `42161` (Arbitrum).
      asset: Currency name, e.g. `USDT`.
      fee: Withdrawal fee in token units (from the estimate-withdraw-fee API).
      receiver: Receiving address; for EVM, the same address the withdraw signature names.

    Returns:
      The signed withdrawal.

    Raises:
      AuthError: The client has no main wallet.

    References:
      - [Official docs](https://asterdex.github.io/aster-api-website/futures-v3/deposit&withdrawal/#withdraw-by-fapiv3-evm-futures)
    """
    request: Request = Request(
      amount=amount, chainId=chain_id, asset=asset, fee=fee, receiver=receiver
    )
    return self.sign_request(request, request_type=Request)

  async def withdraw(
    self,
    *,
    amount: PlainDecimal | str,
    chain_id: int,
    asset: str,
    fee: PlainDecimal | str,
    receiver: str,
    validate: bool | None = None,
  ) -> Withdrawal:
    """Withdraw from the futures wallet to an EVM chain. The main wallet signs the EIP-712 withdraw `Action` (`userNonce`, `userSignature`); the call itself is agent-signed.

    Signs (`sign_withdraw`) and sends (`send_signed`) in one call.

    Args:
      amount: Withdrawal amount in token units.
      chain_id: Withdrawal chain id: `1` (ETH), `56` (BSC) or `42161` (Arbitrum).
      asset: Currency name, e.g. `USDT`.
      fee: Withdrawal fee in token units (from the estimate-withdraw-fee API).
      receiver: Receiving address; for EVM, the same address the withdraw signature names.
      validate: Override this call's response validation; falls back to the client-level default when omitted.

    References:
      - [Official docs](https://asterdex.github.io/aster-api-website/futures-v3/deposit&withdrawal/#withdraw-by-fapiv3-evm-futures)
    """
    signed = self.sign_withdraw(
      amount=amount, chain_id=chain_id, asset=asset, fee=fee, receiver=receiver
    )
    return await self.send_signed(signed, validate=validate)
