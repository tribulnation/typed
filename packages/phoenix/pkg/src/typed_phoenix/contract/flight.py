"""Orders that pay a fee to a builder: whoever brings the trader."""

from ..core.instructions import (
  ETERNAL,
  FLIGHT,
  LOG_AUTHORITY,
  SYSTEM,
  Instruction,
  address_bytes,
  derive,
  discriminator,
  global_state,
  instruction,
  payer,
  permission_account,
  readonly,
  signer,
  trader_account,
  u8,
  u32,
  u64,
  writable,
)
from .exchange import Builder, Exchange, index_accounts

MAX_FEE_BPS = 10_000


def builder_state(builder: str) -> str:
  """The builder's configuration."""
  return derive(
    FLIGHT, address_bytes(ETERNAL), address_bytes(builder), b'builder_state'
  )


class Flight(Builder):
  """Builds the instructions of builders, and of orders that pay them.

  Phoenix caps the fee a builder can set: 0.1% (`fee_bps=10`) when last checked. A higher one
  fails when signed, with `InvalidInstructionData`.
  """

  def register_builder(self, *, fee_bps: int, subaccount: int = 0) -> Instruction:
    """Register the wallet as a builder.

    Args:
      fee_bps: What its orders pay it, in hundredths of a percent. Phoenix caps it.
      subaccount: The wallet's trader account that is paid.

    Raises:
      ValueError: The fee is negative or over 10000.
      AuthError: The client has no wallet.
    """
    accounts = [
      readonly(global_state(FLIGHT)),
      readonly(ETERNAL),
      payer(self._signing_key),
      writable(self._trader(subaccount)),
      writable(builder_state(self._owner)),
      readonly(SYSTEM),
    ]
    data = discriminator('register_builder') + b'\0' + u8(subaccount) + fee(fee_bps)
    return instruction(FLIGHT, accounts, data)

  def update_fee(self, *, fee_bps: int) -> Instruction:
    """Change what the wallet's orders pay it, as a builder. Phoenix caps it.

    Raises:
      ValueError: The fee is negative or over 10000.
      AuthError: The client has no wallet.
    """
    return self._update(discriminator('update_fee') + fee(fee_bps))

  def set_onboarder(self, onboarder: str) -> Instruction:
    """Choose the key that may onboard traders for the wallet, as a builder.

    Raises:
      AuthError: The client has no wallet.
    """
    data = discriminator('set_onboarder_signer') + address_bytes(onboarder)
    return self._update(data)

  def _update(self, data: bytes) -> Instruction:
    """Change the wallet's configuration as a builder."""
    accounts = [
      readonly(global_state(FLIGHT)),
      readonly(ETERNAL),
      signer(self._signing_key),
      writable(builder_state(self._owner)),
    ]
    return instruction(FLIGHT, accounts, data)

  def onboard_trader(
    self, exchange: Exchange, trader: str, *, max_positions: int = 128
  ) -> Instruction:
    """Register and activate a trader's cross-margin account, as a builder. The onboarder key
    signs and pays the account's deposit.

    Args:
      exchange: What `client.exchange.get()` returned.
      trader: The trader's wallet.
      max_positions: How many positions the account can hold.

    Raises:
      AuthError: The client has no wallet.
    """
    keys = exchange['keys']
    authorities = keys['currentAuthorities']
    onboarding = derive(FLIGHT, b'trader_onboarding_authority', address_bytes(ETERNAL))
    accounts = [
      readonly(global_state(FLIGHT)),
      readonly(ETERNAL),
      readonly(self._owner),
      writable(builder_state(self._owner)),
      signer(self._signing_key),
      readonly(onboarding),
      readonly(LOG_AUTHORITY),
      readonly(keys['globalConfig']),
      payer(self._signing_key),
      readonly(trader),
      writable(trader_account(trader)),
      readonly(SYSTEM),
      writable(permission_account(authorities['riskAuthority'], onboarding)),
      writable(permission_account(authorities['marketAuthority'], onboarding)),
      *index_accounts(exchange),
    ]
    data = discriminator('onboard_trader') + u32(max_positions) + u32(0)
    return instruction(FLIGHT, accounts, data)

  def wrap(
    self,
    exchange: Exchange,
    order: Instruction,
    *,
    builder: str,
    fee_bps: int | None = None,
    builder_subaccount: int = 0,
  ) -> Instruction:
    """Make an order pay a builder.

    Args:
      exchange: What `client.exchange.get()` returned.
      order: What `orders` or `conditionals` built to place one. The program takes no other.
      builder: The builder's wallet.
      fee_bps: What to pay, in hundredths of a percent: at most the builder's own fee, which
        is the default.
      builder_subaccount: The builder's trader account that is paid.

    Raises:
      ValueError: The fee is negative or over 10000.
      AuthError: The client has no wallet.
    """
    accounts = [
      readonly(global_state(FLIGHT)),
      readonly(ETERNAL),
      readonly(builder),
      writable(trader_account(builder, builder_subaccount)),
      readonly(builder_state(builder)),
      readonly(self._owner),
      *order['keys'],
    ]
    if self._signing_key != self._owner:
      root = exchange['keys']['currentAuthorities']['rootAuthority']
      transfer = derive(
        FLIGHT, b'collateral_transfer_authority', address_bytes(ETERNAL)
      )
      accounts += [readonly(transfer), writable(permission_account(root, transfer))]
    if fee_bps is None:
      data = discriminator('proxy_instruction')
    else:
      data = discriminator('proxy_instruction_with_fee_override') + b'\1' + fee(fee_bps)
    return instruction(FLIGHT, accounts, data + bytes(order['data']))


def fee(bps: int) -> bytes:
  """An encoded fee.

  Raises:
    ValueError: It is negative or over 10000.
  """
  if not 0 <= bps <= MAX_FEE_BPS:
    raise ValueError(f'The fee must be between 0 and {MAX_FEE_BPS}, not {bps}')
  return u64(bps)
