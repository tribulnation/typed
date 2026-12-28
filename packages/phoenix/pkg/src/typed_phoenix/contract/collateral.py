"""Moving collateral: USDC, SOL and other tokens."""

from decimal import Decimal

from ..core.instructions import (
  EMBER,
  ETERNAL,
  TOKEN,
  USDC,
  AccountMeta,
  Instruction,
  address_bytes,
  derive,
  discriminator,
  instruction,
  option,
  readonly,
  signer,
  token_account,
  u64,
  writable,
)
from ..core.units import USDC_DECIMALS, to_atoms
from .exchange import Exchange, index_accounts, program_accounts
from .spot import SpotCollateral, create_token_account


class Collateral(SpotCollateral):
  """Builds the instructions that move collateral.

  What takes several instructions returns them in a list, to sign in one transaction.
  """

  def deposit(
    self, exchange: Exchange, amount: Decimal, *, subaccount: int = 0
  ) -> list[Instruction]:
    """Deposit USDC from the wallet.

    Args:
      exchange: What `client.exchange.get()` returned.
      amount: In USDC, with up to 6 decimals.
      subaccount: 0 is the cross-margin account, others are isolated.

    Raises:
      ValueError: The amount is not positive or has too many decimals.
      AuthError: The client has no wallet.
    """
    keys = exchange['keys']
    atoms = u64(to_atoms(amount, decimals=USDC_DECIMALS))
    mint = keys['canonicalMint']
    funds = [
      *program_accounts(),
      writable(keys['globalConfig']),
      signer(self._signing_key),
      writable(token_account(self._owner, mint)),
      writable(self._trader(subaccount)),
      writable(keys['globalVault']),
      readonly(TOKEN),
      *index_accounts(exchange),
    ]
    return [
      create_token_account(funder=self._signing_key, owner=self._owner, mint=mint),
      instruction(EMBER, self._ember_accounts(mint), discriminator('deposit') + atoms),
      instruction(ETERNAL, funds, discriminator('deposit_funds') + atoms),
    ]

  def withdraw(
    self,
    exchange: Exchange,
    amount: Decimal,
    *,
    with_fee: bool = False,
    subaccount: int = 0,
  ) -> list[Instruction]:
    """Withdraw USDC to the wallet. Only the wallet itself can sign this.

    The exchange limits how much leaves it over time; past that, the withdrawal waits in a
    queue, and the last instruction, which needs the money, fails the transaction.

    Args:
      exchange: What `client.exchange.get()` returned.
      amount: In USDC, with up to 6 decimals.
      with_fee: Pay the exchange's withdrawal fee, taken from the collateral left.
      subaccount: 0 is the cross-margin account, others are isolated.

    Raises:
      ValueError: The amount is not positive or has too many decimals.
      AuthError: The client has no wallet.
    """
    keys = exchange['keys']
    atoms = u64(to_atoms(amount, decimals=USDC_DECIMALS))
    mint = keys['canonicalMint']
    source = token_account(self._owner, mint)
    funds = [
      *program_accounts(),
      writable(keys['globalConfig']),
      signer(self._signing_key),
      writable(self._trader(subaccount)),
      writable(keys['perpAssetMap']),
      writable(keys['globalVault']),
      writable(source),
      readonly(TOKEN),
      *index_accounts(exchange),
      writable(keys['withdrawQueue']),
    ]
    approve = [writable(source), readonly(ember_state()), signer(self._signing_key)]
    name = 'withdraw_funds_with_fee' if with_fee else 'withdraw_funds'
    return [
      create_token_account(funder=self._signing_key, owner=self._owner, mint=mint),
      create_token_account(funder=self._signing_key, owner=self._owner, mint=USDC),
      instruction(TOKEN, approve, b'\4' + atoms),
      instruction(ETERNAL, funds, discriminator(name) + atoms),
      instruction(
        EMBER, self._ember_accounts(mint), discriminator('withdraw') + option(atoms)
      ),
    ]

  def _ember_accounts(self, mint: str) -> list[AccountMeta]:
    """The accounts that exchange USDC for the token the exchange holds, or back."""
    return [
      signer(self._signing_key),
      readonly(ember_state()),
      readonly(USDC),
      writable(mint),
      writable(token_account(self._owner, USDC)),
      writable(token_account(self._owner, mint)),
      writable(derive(EMBER, address_bytes(ETERNAL), b'vault')),
      readonly(TOKEN),
    ]

  def transfer(
    self, exchange: Exchange, amount: Decimal, *, source: int, destination: int
  ) -> Instruction:
    """Move USDC between two of the wallet's trader accounts.

    Args:
      exchange: What `client.exchange.get()` returned.
      amount: In USDC, with up to 6 decimals.
      source: The subaccount to take it from.
      destination: The subaccount to give it to.

    Raises:
      ValueError: The amount is not positive or has too many decimals.
      AuthError: The client has no wallet.
    """
    atoms = to_atoms(amount, decimals=USDC_DECIMALS)
    accounts = self._transfer_accounts(exchange, source=source, destination=destination)
    data = discriminator('transfer_collateral') + u64(atoms)
    return instruction(ETERNAL, accounts, data)

  def transfer_to_parent(self, exchange: Exchange, *, subaccount: int) -> Instruction:
    """Move all the USDC of an isolated account to the cross-margin one. While it has a
    position, this does nothing.

    Raises:
      AuthError: The client has no wallet.
    """
    accounts = self._transfer_accounts(exchange, source=subaccount, destination=0)
    data = discriminator('transfer_collateral_child_to_parent')
    return instruction(ETERNAL, accounts, data)

  def transfer_to_leverage(
    self, exchange: Exchange, leverage: Decimal, *, source: int, destination: int
  ) -> Instruction:
    """Move the USDC that leaves an account's position at a given leverage.

    Args:
      exchange: What `client.exchange.get()` returned.
      leverage: Such as `Decimal('12.5')`, with up to 4 decimals.
      source: The subaccount to take it from.
      destination: The subaccount to give it to.

    Raises:
      ValueError: The leverage is not positive or has too many decimals.
      AuthError: The client has no wallet.
    """
    accounts = self._transfer_accounts(exchange, source=source, destination=destination)
    bps = to_atoms(leverage, decimals=4)
    data = discriminator('withdraw_to_target_leverage') + u64(bps)
    return instruction(ETERNAL, accounts, data)


def ember_state() -> str:
  """The account that holds Ember's configuration for the exchange."""
  return derive(EMBER, address_bytes(ETERNAL), b'state')
