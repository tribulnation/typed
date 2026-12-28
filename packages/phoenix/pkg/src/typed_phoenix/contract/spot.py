"""Moving SOL and other tokens as collateral."""

from typing_extensions import Literal, NotRequired, ReadOnly
from decimal import Decimal

from typed_core.validation import TypedDict

from ..core.instructions import (
  ASSOCIATED_TOKEN,
  ETERNAL,
  SYSTEM,
  TOKEN,
  AccountMeta,
  Instruction,
  custody_wallet,
  discriminator,
  instruction,
  payer,
  readonly,
  signer,
  token_account,
  u32,
  u64,
  writable,
)
from ..core.units import SOL_DECIMALS, to_atoms
from .exchange import (
  Builder,
  Exchange,
  config_accounts,
  index_accounts,
  program_accounts,
)


class SpotTerms(TypedDict):
  """What the exchange takes of a token as collateral."""

  mint: NotRequired[ReadOnly[str | None]]


class SpotAsset(TypedDict):
  """A token the exchange takes as collateral."""

  symbol: ReadOnly[str]
  decimals: ReadOnly[int]
  spot: NotRequired[ReadOnly[SpotTerms | None]]


def mint_of(asset: SpotAsset) -> str:
  """The token's address.

  Raises:
    ValueError: The asset is USDC or SOL, which have functions of their own.
  """
  mint = (asset.get('spot') or {}).get('mint')
  if mint is None:
    raise ValueError(f'{asset["symbol"]} is not a spot token')
  return mint


def create_token_account(*, funder: str, owner: str, mint: str) -> Instruction:
  """Create a wallet's token account, unless it exists."""
  accounts = [
    payer(funder),
    writable(token_account(owner, mint)),
    readonly(owner),
    readonly(mint),
    readonly(SYSTEM),
    readonly(TOKEN),
  ]
  return instruction(ASSOCIATED_TOKEN, accounts, b'\1')


class SpotCollateral(Builder):
  """Builds the instructions that move collateral other than USDC."""

  def _transfer_accounts(
    self, exchange: Exchange, *, source: int, destination: int
  ) -> list[AccountMeta]:
    """The accounts of a transfer between two trader accounts."""
    keys = exchange['keys']
    return [
      *config_accounts(exchange),
      signer(self._signing_key),
      writable(self._trader(source)),
      writable(self._trader(destination)),
      readonly(keys['perpAssetMap']),
      *index_accounts(exchange),
    ]

  def reserve(self, exchange: Exchange, *, subaccount: int = 0) -> Instruction:
    """Give a trader account the space that collateral other than USDC needs.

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
    return instruction(ETERNAL, accounts, discriminator('realloc_trader'))

  def deposit_sol(
    self, exchange: Exchange, amount: Decimal, *, subaccount: int = 0
  ) -> list[Instruction]:
    """Deposit SOL from the key that signs.

    Args:
      exchange: What `client.exchange.get()` returned.
      amount: In SOL, with up to 9 decimals.
      subaccount: 0 is the cross-margin account, others are isolated.

    Raises:
      ValueError: The amount is not positive or has too many decimals.
      AuthError: The client has no wallet.
    """
    lamports = to_atoms(amount, decimals=SOL_DECIMALS)
    trader = self._trader(subaccount)
    sync = [
      *program_accounts(),
      writable(exchange['keys']['globalConfig']),
      writable(trader),
      *index_accounts(exchange),
    ]
    send = [payer(self._signing_key), writable(trader)]
    return [
      self.reserve(exchange, subaccount=subaccount),
      instruction(SYSTEM, send, u32(2) + u64(lamports)),
      instruction(ETERNAL, sync, discriminator('sync_native')),
    ]

  def withdraw_sol(
    self,
    exchange: Exchange,
    amount: Decimal | Literal['excess'],
    *,
    subaccount: int = 0,
  ) -> Instruction:
    """Withdraw SOL to the wallet. Only the wallet itself can sign this.

    Args:
      exchange: What `client.exchange.get()` returned.
      amount: In SOL, with up to 9 decimals; or `excess`, what was sent to the account but
        does not count as collateral.
      subaccount: 0 is the cross-margin account, others are isolated.

    Raises:
      ValueError: The amount is not positive or has too many decimals.
      AuthError: The client has no wallet.
    """
    keys = exchange['keys']
    accounts = [
      *program_accounts(),
      writable(keys['globalConfig']),
      signer(self._signing_key),
      writable(self._trader(subaccount)),
      writable(keys['perpAssetMap']),
      writable(self._owner),
      writable(keys['withdrawQueue']),
      *index_accounts(exchange),
    ]
    data = discriminator('withdraw_native_sol') + withdrawal(amount, SOL_DECIMALS)
    return instruction(ETERNAL, accounts, data)

  def transfer_sol(
    self, exchange: Exchange, amount: Decimal, *, source: int, destination: int
  ) -> list[Instruction]:
    """Move SOL between two of the wallet's trader accounts.

    Args:
      exchange: What `client.exchange.get()` returned.
      amount: In SOL, with up to 9 decimals.
      source: The subaccount to take it from.
      destination: The subaccount to give it to.

    Raises:
      ValueError: The amount is not positive or has too many decimals.
      AuthError: The client has no wallet.
    """
    atoms = to_atoms(amount, decimals=SOL_DECIMALS)
    accounts = self._transfer_accounts(exchange, source=source, destination=destination)
    data = discriminator('transfer_native_sol') + u64(atoms)
    return [
      self.reserve(exchange, subaccount=destination),
      instruction(ETERNAL, accounts, data),
    ]

  def transfer_sol_to_parent(
    self, exchange: Exchange, *, subaccount: int
  ) -> Instruction:
    """Move all the SOL of an isolated account to the cross-margin one. While it has a
    position, this does nothing.

    Raises:
      AuthError: The client has no wallet.
    """
    accounts = self._transfer_accounts(exchange, source=subaccount, destination=0)
    data = discriminator('transfer_native_sol_from_child_to_parent')
    return instruction(ETERNAL, accounts, data)

  def deposit_spot(
    self, exchange: Exchange, asset: SpotAsset, amount: Decimal, *, subaccount: int = 0
  ) -> list[Instruction]:
    """Deposit a token from the wallet.

    Args:
      exchange: What `client.exchange.get()` returned.
      asset: The token, as the exchange lists its collateral.
      amount: In units of the token.
      subaccount: 0 is the cross-margin account, others are isolated.

    Raises:
      ValueError: The amount is not positive or has too many decimals, or the asset is USDC
        or SOL.
      AuthError: The client has no wallet.
    """
    mint, keys = mint_of(asset), exchange['keys']
    atoms = to_atoms(amount, decimals=asset['decimals'])
    trader = self._trader(subaccount)
    custody = custody_wallet(trader)
    held = token_account(custody, mint)
    send = [
      writable(token_account(self._owner, mint)),
      writable(held),
      signer(self._signing_key),
    ]
    sync = [
      *config_accounts(exchange),
      writable(keys['perpAssetMap']),
      readonly(mint),
      writable(trader),
      readonly(held),
      *index_accounts(exchange),
    ]
    return [
      self.reserve(exchange, subaccount=subaccount),
      create_token_account(funder=self._signing_key, owner=custody, mint=mint),
      instruction(TOKEN, send, b'\3' + u64(atoms)),
      instruction(ETERNAL, sync, discriminator('sync_spot')),
    ]

  def withdraw_spot(
    self,
    exchange: Exchange,
    asset: SpotAsset,
    amount: Decimal | Literal['excess'],
    *,
    with_fee: bool = False,
    subaccount: int = 0,
  ) -> list[Instruction]:
    """Withdraw a token to the wallet. Only the wallet itself can sign this.

    Args:
      exchange: What `client.exchange.get()` returned.
      asset: The token, as the exchange lists its collateral.
      amount: In units of the token; or `excess`, what was sent to the account but does not
        count as collateral.
      with_fee: Pay the exchange's withdrawal fee, taken from the USDC collateral.
      subaccount: 0 is the cross-margin account, others are isolated.

    Raises:
      ValueError: The amount is not positive or has too many decimals, or the asset is USDC
        or SOL.
      AuthError: The client has no wallet.
    """
    mint, keys = mint_of(asset), exchange['keys']
    trader = self._trader(subaccount)
    custody = custody_wallet(trader)
    accounts = [
      *program_accounts(),
      writable(keys['globalConfig']),
      signer(self._signing_key),
      writable(trader),
      writable(keys['perpAssetMap']),
      readonly(mint),
      readonly(custody),
      writable(token_account(custody, mint)),
      writable(token_account(self._owner, mint)),
      readonly(TOKEN),
      writable(keys['withdrawQueue']),
      *index_accounts(exchange),
    ]
    name = 'withdraw_spot_with_fee' if with_fee else 'withdraw_spot'
    data = discriminator(name) + withdrawal(amount, asset['decimals'])
    return [
      create_token_account(funder=self._signing_key, owner=self._owner, mint=mint),
      instruction(ETERNAL, accounts, data),
    ]

  def transfer_spot(
    self,
    exchange: Exchange,
    asset: SpotAsset,
    amount: Decimal,
    *,
    source: int,
    destination: int,
  ) -> list[Instruction]:
    """Move a token between two of the wallet's trader accounts.

    Args:
      exchange: What `client.exchange.get()` returned.
      asset: The token, as the exchange lists its collateral.
      amount: In units of the token.
      source: The subaccount to take it from.
      destination: The subaccount to give it to.

    Raises:
      ValueError: The amount is not positive or has too many decimals, or the asset is USDC
        or SOL.
      AuthError: The client has no wallet.
    """
    atoms = to_atoms(amount, decimals=asset['decimals'])
    data = discriminator('transfer_spot') + u64(atoms)
    return [
      self.reserve(exchange, subaccount=destination),
      *self._move_spot(exchange, asset, data, source=source, destination=destination),
    ]

  def transfer_spot_to_parent(
    self, exchange: Exchange, asset: SpotAsset, *, subaccount: int
  ) -> list[Instruction]:
    """Move all of a token of an isolated account to the cross-margin one. While it has a
    position, this does nothing.

    Raises:
      ValueError: The asset is USDC or SOL.
      AuthError: The client has no wallet.
    """
    data = discriminator('transfer_spot_from_child_to_parent')
    return self._move_spot(exchange, asset, data, source=subaccount, destination=0)

  def _move_spot(
    self,
    exchange: Exchange,
    asset: SpotAsset,
    data: bytes,
    *,
    source: int,
    destination: int,
  ) -> list[Instruction]:
    """Move a token between trader accounts, first creating the account that receives it."""
    mint = mint_of(asset)
    held = custody_wallet(self._trader(source))
    received = custody_wallet(self._trader(destination))
    transfer = self._transfer_accounts(exchange, source=source, destination=destination)
    accounts = [
      *program_accounts(),
      readonly(mint),
      readonly(held),
      writable(token_account(held, mint)),
      writable(token_account(received, mint)),
      readonly(TOKEN),
      *transfer[2:],
    ]
    return [
      create_token_account(funder=self._signing_key, owner=received, mint=mint),
      instruction(ETERNAL, accounts, data),
    ]


def withdrawal(amount: Decimal | Literal['excess'], decimals: int) -> bytes:
  """What to withdraw: only the excess, or an amount that spends it first."""
  if amount == 'excess':
    return b'\0'
  else:
    return b'\1' + u64(to_atoms(amount, decimals=decimals))
