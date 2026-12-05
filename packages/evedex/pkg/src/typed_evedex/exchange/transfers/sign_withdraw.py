"""Withdrawals in two steps: sign now, send later."""

from typed_core.decimals import PlainDecimal
from typed_core.validation import validator
from typing_extensions import Literal

from typed_evedex.core.withdrawal import (
  WITHDRAW_PATH,
  SignedWithdrawal,
  signed_withdrawal,
)
from typed_evedex.schemas import Transfer

from .withdraw import Request, TwoFactorCode, Withdraw


class SignWithdraw(Withdraw):
  """`withdraw`, split into `sign_withdraw` (offline) and `send_signed`."""

  def sign_withdraw(
    self,
    recipient: str,
    *,
    currency: Literal['usdt'] | None = None,
    amount: PlainDecimal | str,
    twofa: TwoFactorCode | None = None,
  ) -> SignedWithdrawal:
    """Sign a withdrawal without sending it, to persist it before `send_signed`.

    Needs the wallet private key; makes no network call. The amount is rounded down to 8
    places before signing. A `twofa` code is part of the body and goes stale with time,
    so a withdrawal that needs one should be sent soon after it is signed.

    Args:
      recipient: Recipient wallet address.
      currency: Currency to withdraw.
      amount: Amount to withdraw.
      twofa: Two-factor code, for an account with 2FA enabled.

    Returns:
      The signed body, with the signature and its digest.

    Raises:
      AuthError: The client has no wallet private key.
      LogicError: The amount is not a non-negative number.

    Examples:
      ```python
      signed = client.exchange.transfers.sign_withdraw('0x...', amount='25')
      ```
    """
    request: Request = Request(recipient=recipient, amount=amount)
    if currency is not None:
      request['currency'] = currency
    if twofa is not None:
      request['twofa'] = twofa
    prepared = self.prepare(
      request,
      method='POST',
      path=WITHDRAW_PATH,
      meta={'auth': 'private', 'sign': 'withdraw'},
      request_type=Request,
    )
    return signed_withdrawal(prepared.body, chain_id=self.client.chain_id)

  async def send_signed(
    self, signed: SignedWithdrawal, *, validate: bool | None = None
  ) -> Transfer:
    """Send a withdrawal from `sign_withdraw`, its body unchanged.

    Only the session or API key is added. Sending the same withdrawal twice withdraws
    twice: the signature carries no nonce.

    Args:
      signed: The signed withdrawal.
      validate: Override this call's response validation; falls back to the client-level
        default when omitted.

    Returns:
      The transfer the venue created, with its `id`.

    Raises:
      AuthError: The client has no credential, or the venue rejected the signature.
      BadRequest: The venue refused the withdrawal.
    """
    return await self.client.request(
      'POST',
      WITHDRAW_PATH,
      content=signed.body,
      auth='private',
      validator=validator(Transfer),
      validate=validate,
    )

  async def withdraw(
    self,
    recipient: str,
    *,
    currency: Literal['usdt'] | None = None,
    amount: PlainDecimal | str,
    twofa: TwoFactorCode | None = None,
    validate: bool | None = None,
  ) -> Transfer:
    """Withdraw from the trading balance to a wallet: `sign_withdraw`, then `send_signed`.

    Signed as EIP-712 `withdraw` (recipient, and amount rounded down to 8 places). Funds
    are locked as soon as the request is accepted; only funds not reserved by positions or
    orders can be withdrawn.

    Args:
      recipient: Recipient wallet address.
      currency: Currency to withdraw.
      amount: Amount to withdraw.
      twofa: Two-factor code, for an account with 2FA enabled.
      validate: Override this call's response validation; falls back to the client-level
        default when omitted.
    """
    return await self.send_signed(
      self.sign_withdraw(recipient, currency=currency, amount=amount, twofa=twofa),
      validate=validate,
    )
