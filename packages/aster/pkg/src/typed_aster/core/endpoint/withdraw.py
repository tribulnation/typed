"""Base of the EVM withdraw endpoints: one call, or a sign step and a send step.

`sign_withdraw` (on each endpoint) signs the withdraw `Action` with the main wallet and
returns a `SignedWithdrawal` without sending anything; `send_signed` adds the agent's
request signature and sends it unchanged.
"""

from typing_extensions import Any, ClassVar

from typed_core.validation import validator

from typed_aster.schemas import Withdrawal

from ..exc import LogicError
from ..transport.http import HttpRpcClient
from ..withdrawal import SignedWithdrawal
from .rpc import RpcEndpoint
from .wire import dump_request


WITHDRAWAL = validator(Withdrawal)
"""Validates the reply to a withdrawal."""


class WithdrawEndpoint(RpcEndpoint):
  """An EVM withdraw endpoint, sent over the Binance-style HTTP transport."""

  withdraw_path: ClassVar[str]
  """The endpoint path, relative to the surface's base URL."""

  def http_client(self) -> HttpRpcClient:
    """The HTTP transport, which holds the credentials.

    Raises:
      LogicError: The endpoint was built on another transport.
    """
    if not isinstance(self.client, HttpRpcClient):
      raise LogicError('Withdrawals are signed and sent by the HTTP transport.')
    return self.client

  def sign_request(self, request: Any, *, request_type: type) -> SignedWithdrawal:
    """Sign one withdrawal request with the main wallet, without sending it."""
    params = dump_request(request, request_type) or {}
    return self.http_client().sign_withdrawal(self.withdraw_path, list(params.items()))

  async def send_signed(
    self, signed: SignedWithdrawal, *, validate: bool | None = None
  ) -> Withdrawal:
    """Send a withdrawal signed by `sign_withdraw`, exactly as signed.

    The agent wallet signs the request (`user`, `signer`, a fresh `nonce`) at send time;
    the withdrawal's own query string is sent unchanged.

    Args:
      signed: The withdrawal, as `sign_withdraw` returned it (or rebuilt from its fields).
      validate: Override this call's response validation; falls back to the client-level default when omitted.

    Returns:
      The accepted withdrawal: `withdrawId` and `hash`.

    Raises:
      ValueError: `signed` was built for another endpoint, network or account.
      AuthError: The client has no agent wallet.

    Examples:
      ```python
      signed = client.futures.wallet.sign_withdraw(
        chain_id=56, asset='USDT', amount='10', fee='0.5', receiver=address
      )
      store(dataclasses.asdict(signed))  # persist before sending
      result = await client.futures.wallet.send_signed(signed)
      ```
    """
    return await self.http_client().send_withdrawal(
      signed, path=self.withdraw_path, validator=WITHDRAWAL, validate=validate
    )
