"""What a Solana instruction is made of: programs, derived addresses, accounts and bytes."""

from typing_extensions import Sequence
from functools import lru_cache
from hashlib import sha256

from typed_core.validation import TypedDict

ETERNAL = 'EtrnLzgbS7nMMy5fbD42kXiUzGg8XQzJ972Xtk1cjWih'
"""The exchange."""
EMBER = 'EMBERpYNE6ehWmXymZZS2skiFmCa9V5dp14e1iduM5qy'
"""Exchanges USDC for the token the exchange holds as collateral, one to one."""
HAWKEYE = 'RiSeVw3ZjNfsaXPRb4mgaqYaEEt41pNNJoDvVh7pgQj'
"""Read-only views."""
FLIGHT = 'F1ightu9cujFYo34k9CabifLrJT8qzfDVM2Q7BqhJn2W'
"""Orders that pay a fee to a builder."""
FLICKER = 'FLickryJ5sBSyBRj7sSzMnsP93jvPxEqNKjvG49q9CEU'
"""TWAP orders."""

LOG_AUTHORITY = 'GdxfTLSsdSY37G6fZoYtdGDSfgFnbT2EmRpuePZxWShS'
USDC = 'EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v'
SYSTEM = '11111111111111111111111111111111'
TOKEN = 'TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA'
ASSOCIATED_TOKEN = 'ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL'
COMPUTE_BUDGET = 'ComputeBudget111111111111111111111111111111'


class AccountMeta(TypedDict):
  """An account an instruction uses."""

  pubkey: str
  isSigner: bool
  isWritable: bool


class Instruction(TypedDict):
  """One instruction of a transaction, in the shape the API builds them."""

  programId: str
  keys: list[AccountMeta]
  data: list[int]


def readonly(address: str) -> AccountMeta:
  """An account that is only read."""
  return {'pubkey': address, 'isSigner': False, 'isWritable': False}


def writable(address: str) -> AccountMeta:
  """An account that is written."""
  return {'pubkey': address, 'isSigner': False, 'isWritable': True}


def signer(address: str) -> AccountMeta:
  """An account that signs."""
  return {'pubkey': address, 'isSigner': True, 'isWritable': False}


def payer(address: str) -> AccountMeta:
  """An account that signs and is written."""
  return {'pubkey': address, 'isSigner': True, 'isWritable': True}


def instruction(program: str, keys: Sequence[AccountMeta], data: bytes) -> Instruction:
  """An instruction to `program`."""
  return {'programId': program, 'keys': list(keys), 'data': list(data)}


def discriminator(name: str, *, namespace: str = 'global') -> bytes:
  """The eight bytes that name an instruction, or a view's reply."""
  return sha256(f'{namespace}:{name}'.encode()).digest()[:8]


def unsigned(value: int, size: int) -> bytes:
  """A little-endian unsigned integer of `size` bytes.

  Raises:
    ValueError: It does not fit.
  """
  if not 0 <= value < 1 << 8 * size:
    raise ValueError(f'{value} does not fit in {size} unsigned bytes')
  return value.to_bytes(size, 'little')


def u8(value: int) -> bytes:
  """One byte."""
  return unsigned(value, 1)


def u32(value: int) -> bytes:
  """Four bytes."""
  return unsigned(value, 4)


def u64(value: int) -> bytes:
  """Eight bytes."""
  return unsigned(value, 8)


def u128(value: int) -> bytes:
  """Sixteen bytes."""
  return unsigned(value, 16)


def option(value: bytes | None) -> bytes:
  """An encoded value that may be missing."""
  if value is None:
    return b'\0'
  else:
    return b'\1' + value


def vector(items: Sequence[bytes]) -> bytes:
  """A list of encoded values."""
  return u32(len(items)) + b''.join(items)


def address_bytes(address: str) -> bytes:
  """The 32 bytes of an address.

  Raises:
    ValueError: It is not a Solana address.
  """
  from solders.pubkey import Pubkey

  return bytes(Pubkey.from_string(address))


@lru_cache(maxsize=4096)
def derive(program: str, *seeds: bytes) -> str:
  """The address `program` derives from `seeds`."""
  from solders.pubkey import Pubkey

  return str(Pubkey.find_program_address(seeds, Pubkey.from_string(program))[0])


def global_state(program: str) -> str:
  """The account of `FLIGHT` or `FLICKER` for the exchange. That of `FLICKER` also places the
  TWAP orders, once the wallet lets it."""
  return derive(program, address_bytes(ETERNAL), b'global_state')


def trader_account(authority: str, subaccount: int = 0) -> str:
  """A wallet's trader account: 0 is the cross-margin one, others are isolated."""
  seeds = b'\0' + u8(subaccount)
  return derive(ETERNAL, b'trader', address_bytes(authority), seeds)


def permission_account(authority: str, delegate: str) -> str:
  """What `authority` lets `delegate` do."""
  return derive(
    ETERNAL, b'permission', address_bytes(authority), address_bytes(delegate)
  )


def conditional_orders_account(trader: str) -> str:
  """The conditional orders of a trader account."""
  return derive(ETERNAL, b'conditional_orders', address_bytes(trader))


def stop_loss_account(trader: str, asset_id: int) -> str:
  """The stop losses of a trader account in one market."""
  return derive(ETERNAL, b'stoploss', address_bytes(trader), u64(asset_id))


def custody_wallet(trader: str) -> str:
  """The owner of the tokens a trader account holds as spot collateral."""
  return derive(ETERNAL, b'wallet', address_bytes(trader))


def token_account(owner: str, mint: str) -> str:
  """A wallet's associated token account."""
  return derive(
    ASSOCIATED_TOKEN, address_bytes(owner), address_bytes(TOKEN), address_bytes(mint)
  )
