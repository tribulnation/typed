"""Base class of the `funds` section: a REST endpoint that can also sign a withdrawal
without sending it, and send a signed one later."""

from typing_extensions import TYPE_CHECKING
from dataclasses import dataclass

from typed_core.validation import validator

from ..signing import SignedWithdrawal
from .rpc import RpcEndpoint
from .wire import dump_request

if TYPE_CHECKING:
  from typed_extended.funds.withdraw import Request as WithdrawalRequest


@dataclass(kw_only=True, frozen=True)
class FundsEndpoint(RpcEndpoint):
  """REST endpoint with the two steps of a withdrawal: `sign_withdraw`, then `send_signed`."""

  async def sign_withdraw(
    self, withdrawal_request: 'WithdrawalRequest'
  ) -> SignedWithdrawal:
    """Sign a withdrawal with the account's Stark key without sending it, so it can be
    stored first and sent with `send_signed`.

    Async because the signature covers venue data it reads (and caches): the asset's Stark
    id and resolution (`GET /info/assets`) and, when `accountId` or the recipient is
    omitted, the API key's account and its `bridgeStarknetAddress`
    (`GET /user/account/info`). It never sends the withdrawal.

    Args:
      withdrawal_request: The withdrawal, by destination (as for `withdraw`).

    Returns:
      The signed withdrawal: the exact body, plus its nonce, expiration and message hash.

    Raises:
      AuthError: The client has no Stark private key and vault.
      BadRequest: The withdrawal is incomplete, or a Starknet withdrawal has no `recipient`.

    Examples:
      ```python
      signed = await client.funds.sign_withdraw(
        {'chainId': 'ARB', 'amount': Decimal('25'), 'asset': 'USD', 'quoteId': quote_id}
      )
      ```

    References:
      - [Official docs](https://api.docs.extended.exchange/#withdrawals)
    """
    from typed_extended.funds.withdraw import Request

    return await self.client.sign_withdrawal(dump_request(withdrawal_request, Request))

  async def send_signed(
    self, signed: SignedWithdrawal, *, validate: bool | None = None
  ) -> int:
    """Send a withdrawal signed by `sign_withdraw`, body unchanged, with the API key.

    Args:
      signed: The signed withdrawal (possibly rebuilt from storage).
      validate: Override this call's response validation; falls back to the client-level
        default when omitted.

    Returns:
      The withdrawal id Extended assigns.

    Raises:
      BadRequest: `signed` was signed for another network.

    Examples:
      ```python
      withdrawal_id = await client.funds.send_signed(signed)
      ```

    References:
      - [Official docs](https://api.docs.extended.exchange/#withdrawals)
    """
    return await self.client.send_withdrawal(
      signed, validator=validator(int), validate=validate
    )
