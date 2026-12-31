"""Registering and configuring trader accounts."""

from ..core.instructions import (
  ETERNAL,
  SYSTEM,
  Instruction,
  discriminator,
  instruction,
  payer,
  permission_account,
  readonly,
  signer,
  trader_account,
  u8,
  u32,
  vector,
  writable,
)
from .exchange import Builder, Exchange, config_accounts, index_accounts

CAPABILITIES = bytes([0, 1, 1, 1, 3, 1, 2, 1, 4, 1, 5, 1])
"""Every capability of a trader account, each switched on."""


class Accounts(Builder):
  """Builds the instructions that register and configure trader accounts."""

  def register(
    self, exchange: Exchange, *, max_positions: int = 128, subaccount: int = 0
  ) -> Instruction:
    """Create a trader account. It cannot trade until Phoenix activates it, which `onboard`
    does with a key of theirs, or `sync_from_parent` for an isolated one.

    Args:
      exchange: What `client.exchange.get()` returned.
      max_positions: How many it can hold: 1 for an isolated account.
      subaccount: 0 is the cross-margin account, others are isolated.

    Raises:
      AuthError: The client has no wallet.
    """
    accounts = [
      *config_accounts(exchange),
      payer(self._signing_key),
      readonly(self._owner),
      writable(self._trader(subaccount)),
      readonly(SYSTEM),
    ]
    data = (
      discriminator('register_trader')
      + u32(max_positions)
      + u32(0)
      + u8(0)
      + u8(subaccount)
    )
    return instruction(ETERNAL, accounts, data)

  def onboard(self, exchange: Exchange, trader: str) -> Instruction:
    """Activate a wallet's cross-margin account, as a key that Phoenix lets onboard traders.

    Args:
      exchange: What `client.exchange.get()` returned.
      trader: The wallet to activate.

    Raises:
      AuthError: The client has no wallet.
    """
    keys = exchange['keys']
    onboarder = self._signing_key
    authority = keys['currentAuthorities']['riskAuthority']
    accounts = [
      *config_accounts(exchange),
      signer(onboarder),
      writable(permission_account(authority, onboarder)),
      writable(trader_account(trader)),
      *index_accounts(exchange),
    ]
    data = (
      discriminator('set_trader_capabilities_delegated')
      + u32(len(CAPABILITIES) // 2)
      + CAPABILITIES
    )
    return instruction(ETERNAL, accounts, data)

  def delegate(
    self, exchange: Exchange, position_authority: str, *, subaccount: int = 0
  ) -> Instruction:
    """Let another key trade for a trader account. It replaces the one before. Only the
    wallet itself can sign this.

    The key cannot withdraw, but it can take the collateral by swapping it at any price,
    unless `update_preferences(exchange, position_authority_swap=False)` turned that off. Many
    older accounts have it on: sign both together.

    Args:
      exchange: What `client.exchange.get()` returned.
      position_authority: The key; the wallet's own address takes the right back.
      subaccount: 0 is the cross-margin account, others are isolated.

    Raises:
      AuthError: The client has no wallet.
    """
    accounts = [
      *config_accounts(exchange),
      signer(self._signing_key),
      writable(self._trader(subaccount)),
      readonly(position_authority),
    ]
    return instruction(ETERNAL, accounts, discriminator('delegate_trader'))

  def sync_from_parent(self, exchange: Exchange, *, subaccount: int) -> Instruction:
    """Give an isolated account the activation, fees and position authority of the
    cross-margin one.

    Raises:
      AuthError: The client has no wallet.
    """
    keys = exchange['keys']
    accounts = [
      *config_accounts(exchange),
      readonly(self._owner),
      readonly(self._trader(0)),
      writable(self._trader(subaccount)),
      *[writable(key) for key in keys['globalTraderIndex']],
    ]
    return instruction(ETERNAL, accounts, discriminator('sync_parent_to_child'))

  def update_preferences(
    self,
    exchange: Exchange,
    *,
    collateral_sweep: bool | None = None,
    position_authority_swap: bool | None = None,
    subaccount: int = 0,
  ) -> Instruction:
    """Change what others may do with a trader account.

    Args:
      exchange: What `client.exchange.get()` returned.
      collateral_sweep: Whether anyone may move an isolated account's idle collateral back
        to the cross-margin one. By default, unchanged.
      position_authority_swap: Whether the position authority may swap collateral. It can
        then name any price, and so take it. By default, unchanged.
      subaccount: 0 is the cross-margin account, others are isolated.

    Raises:
      ValueError: Nothing to change.
      AuthError: The client has no wallet.
    """
    toggles = [
      u8(target) + u8(value)
      for target, value in enumerate((collateral_sweep, position_authority_swap))
      if value is not None
    ]
    if not toggles:
      raise ValueError('Give a preference to change')
    accounts = [
      *config_accounts(exchange),
      signer(self._signing_key),
      readonly(self._signing_key),
      writable(self._trader(subaccount)),
    ]
    data = discriminator('update_trader_preference_bits') + vector(toggles)
    return instruction(ETERNAL, accounts, data)

  def update_state(self, exchange: Exchange, *, subaccount: int = 0) -> Instruction:
    """Settle the funding a trader account owes or is owed. Anyone may do it.

    Raises:
      AuthError: The client has no wallet.
    """
    keys = exchange['keys']
    accounts = [
      *config_accounts(exchange),
      writable(self._trader(subaccount)),
      readonly(keys['perpAssetMap']),
      *index_accounts(exchange),
    ]
    return instruction(ETERNAL, accounts, discriminator('update_trader_state'))
