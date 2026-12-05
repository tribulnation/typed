"""Base of every gateway endpoint: the engine core plus the hand-written gateway methods,
signing a withdrawal without sending it and sending one signed earlier."""

from typing_extensions import TYPE_CHECKING

from ..withdrawal import SignedWithdrawal
from .engine import EngineEndpoint, Transport
from .wire import dump_request

if TYPE_CHECKING:
  # The generated endpoint modules subclass this one, so they are imported where used.
  from typed_nado.core.types import IntegerString
  from typed_nado.gateway.withdraw_collateral import WithdrawCollateral
  from typed_nado.gateway.withdraw_collateral_v2 import WithdrawCollateralV2


class GatewayEndpoint(EngineEndpoint):
  """The engine core, plus sign-only twins of `withdraw_collateral` and
  `withdraw_collateral_v2` and `send_signed` to submit what they return."""

  def sign_withdraw_collateral(
    self,
    tx: 'WithdrawCollateral',
    *,
    spot_leverage: bool | None = None,
  ) -> SignedWithdrawal:
    """Sign a `withdraw_collateral` without sending it, to persist before `send_signed`.

    Takes the same values as `withdraw_collateral`, except that `tx.nonce` is required:
    signing makes no network call, so it cannot fetch the owner's `tx_nonce` itself.

    Args:
      tx: The EIP-712 `WithdrawCollateral` struct to sign; `nonce` is the owner wallet's
        next `tx_nonce` (`nonces`), `sender` defaults to the client's subaccount.
      spot_leverage: Whether the withdrawal may borrow; when false it fails if it would
        cause a borrow on the subaccount. The venue defaults it to true.

    Returns:
      The signed execute, with the `nonce` and `digest` to reconcile it by.

    Raises:
      AuthError: The client was built with `public=True`.
      BadRequest: `tx.nonce` is missing, or a field does not fit its type.

    Examples:
      ```python
      nonces = await client.gateway.nonces(client.credentials.owner)
      signed = client.gateway.sign_withdraw_collateral(
        {'productId': 0, 'amount': 25 * 10**6, 'nonce': nonces['tx_nonce']}
      )
      await client.gateway.send_signed(signed)
      ```

    References:
      - [Official docs](https://docs.nado.xyz/developer-resources/api/gateway/executes/withdraw-collateral)
    """
    from typed_nado.gateway.withdraw_collateral import Request

    request = Request(tx=tx)
    if spot_leverage is not None:
      request['spot_leverage'] = spot_leverage
    return self.client.sign_withdrawal(
      'withdraw_collateral', dump_request(request, Request)
    )

  def sign_withdraw_collateral_v2(
    self,
    tx: 'WithdrawCollateralV2',
    *,
    spot_leverage: bool | None = None,
    max_fee_x18: 'IntegerString | None' = None,
  ) -> SignedWithdrawal:
    """Sign a `withdraw_collateral_v2` without sending it, to persist before `send_signed`.

    Takes the same values as `withdraw_collateral_v2`, except that `tx.nonce` is required:
    signing makes no network call, so it cannot fetch the owner's `tx_nonce` itself.

    Args:
      tx: The EIP-712 `WithdrawCollateralV2` struct to sign; `nonce` is the owner wallet's
        next `tx_nonce` (`nonces`), `sender` defaults to the client's subaccount.
      spot_leverage: Whether the withdrawal may borrow; when false it fails if it would
        cause a borrow on the subaccount. The venue defaults it to true.
      max_fee_x18: Highest fee accepted, in the product's x18 units. Not signed, but part
        of the stored body.

    Returns:
      The signed execute, with the `nonce` and `digest` to reconcile it by.

    Raises:
      AuthError: The client was built with `public=True`.
      BadRequest: `tx.nonce` is missing, or a field does not fit its type.

    References:
      - [Official docs](https://docs.nado.xyz/developer-resources/api/gateway/executes/withdraw-collateral#withdraw-collateral-v2)
    """
    from typed_nado.gateway.withdraw_collateral_v2 import Request

    request = Request(tx=tx)
    if spot_leverage is not None:
      request['spot_leverage'] = spot_leverage
    if max_fee_x18 is not None:
      request['max_fee_x18'] = max_fee_x18
    return self.client.sign_withdrawal(
      'withdraw_collateral_v2', dump_request(request, Request)
    )

  async def send_signed(
    self,
    signed: SignedWithdrawal,
    *,
    validate: bool | None = None,
    transport: Transport = 'http',
  ) -> None:
    """Send a withdrawal signed by `sign_withdraw_collateral` or
    `sign_withdraw_collateral_v2`, byte for byte as signed.

    Args:
      signed: The signed withdrawal, as returned or rebuilt from its stored fields.
      validate: Accepted for symmetry with `withdraw_collateral`: a withdrawal returns no
        data to validate.
      transport: Transport to send this call over.

    Raises:
      AuthError: The venue rejected the signature.
      BadRequest: The venue refused the withdrawal (a spent nonce, say).
      RateLimited: The venue throttled the request.
      ApiError: Any other venue error.
    """
    await self.client.send_withdrawal(signed, transport=transport)
