"""Exchange action signing: msgpack action-hashing plus the two EIP-712 payload shapes
Hyperliquid signs against ("L1 actions" and "user-signed actions", see
`spec/discovery.md`'s Authentication section). Unlike a header/token-signing venue, the
signature this produces is embedded directly in the request body (`ExchangeRequest`'s
`signature` field) -- built by each leaf endpoint method before it ever reaches the
transport, not attached generically by an `authed_request()`.
"""

from typing_extensions import Any, Mapping, Sequence
from decimal import Decimal
from weakref import WeakKeyDictionary

import msgpack
from eth_account.messages import encode_typed_data
from eth_account.signers.local import LocalAccount
from eth_typing import Hash32
from eth_utils import keccak, to_hex  # type: ignore (pyright bug apparently)

# `coincurve` has no wheels for every Python (none for 3.14); without it, sign through
# `eth_account` (see `sign_digest`).
try:
  from coincurve import PrivateKey
except ImportError:
  PrivateKey = None


def address_to_bytes(address: str) -> bytes:
  """Convert a hex EVM address to bytes."""
  return bytes.fromhex(address[2:] if address.startswith('0x') else address)


def stringify_decimals(value: Any) -> Any:
  """Recursively convert every `Decimal` nested in `value` to its `str` wire form.

  A top-level `decimal-string`-formatted action parameter is already stringified at the
  point its own wire dict entry is built (`client_generation.python.code.http.
  HttpRequest.param_value`); this catches what that can't reach -- a `Decimal` nested
  inside an array-of-objects or object-valued parameter, such as `order`'s own per-row
  `p`/`s` fields. Left unconverted, neither `action_hash`'s `msgpack.packb` below nor the
  JSON request body can serialize a raw `Decimal` at all -- `order`/`modify`/`modify_orders`/
  `twap_order` all failed this way (`TypeError: can not serialize 'decimal.Decimal'
  object`) before every generated exchange action started calling this on its own `action`
  dict just before signing.
  """
  if isinstance(value, Decimal):
    return str(value)
  if isinstance(value, dict):
    return {k: stringify_decimals(v) for k, v in value.items()}
  if isinstance(value, (list, tuple)):
    return [stringify_decimals(v) for v in value]
  return value


def action_hash(
  action: Mapping[str, Any],
  vault_address: str | None,
  nonce: int,
  expires_after: int | None,
) -> bytes:
  """Build the Hyperliquid L1 action hash used for signing."""
  data: bytes = msgpack.packb(action)  # pyright: ignore[reportAssignmentType]
  data += nonce.to_bytes(8, 'big')
  if vault_address is None:
    data += b'\x00'
  else:
    data += b'\x01'
    data += address_to_bytes(vault_address)
  if expires_after is not None:
    data += b'\x00'
    data += expires_after.to_bytes(8, 'big')
  return keccak(data)


def construct_phantom_agent(hash_bytes: bytes, mainnet: bool) -> dict[str, Any]:
  """Build the phantom agent payload for L1 action signing."""
  return {'source': 'a' if mainnet else 'b', 'connectionId': hash_bytes}


def l1_payload(phantom_agent: Mapping[str, Any]) -> dict[str, Any]:
  """Build the EIP-712 payload for Hyperliquid L1 action signing."""
  return {
    'domain': {
      'chainId': 1337,
      'name': 'Exchange',
      'verifyingContract': '0x0000000000000000000000000000000000000000',
      'version': '1',
    },
    'types': {
      'Agent': [
        {'name': 'source', 'type': 'string'},
        {'name': 'connectionId', 'type': 'bytes32'},
      ],
      'EIP712Domain': [
        {'name': 'name', 'type': 'string'},
        {'name': 'version', 'type': 'string'},
        {'name': 'chainId', 'type': 'uint256'},
        {'name': 'verifyingContract', 'type': 'address'},
      ],
    },
    'primaryType': 'Agent',
    'message': phantom_agent,
  }


def sign_inner(wallet: LocalAccount, data: Mapping[str, Any]) -> dict[str, Any]:
  """Sign EIP-712 data and return Hyperliquid's signature shape."""
  structured_data = encode_typed_data(full_message=dict(data))
  signed = wallet.sign_message(structured_data)
  return {'r': to_hex(signed['r']), 's': to_hex(signed['s']), 'v': signed['v']}


EIP712_DOMAIN_TYPEHASH = keccak(
  b'EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)'
)
AGENT_TYPEHASH = keccak(b'Agent(string source,bytes32 connectionId)')
L1_DOMAIN_SEPARATOR = keccak(
  EIP712_DOMAIN_TYPEHASH
  + keccak(b'Exchange')
  + keccak(b'1')
  + (1337).to_bytes(32, 'big')
  + bytes(32)  # verifyingContract: the zero address
)
"""Domain separator of `l1_payload`'s fixed domain (`Exchange` v1, chainId 1337)."""


def l1_digest(hash_bytes: bytes, mainnet: bool) -> bytes:
  """The EIP-712 digest of `l1_payload(construct_phantom_agent(hash_bytes, mainnet))`.

  Computed directly, `keccak(0x1901 || domain || keccak(AGENT_TYPEHASH ||
  keccak(source) || connectionId))`, instead of rebuilding and re-parsing the payload
  through `eth_account` on every action.
  """
  source = b'a' if mainnet else b'b'
  struct_hash = keccak(AGENT_TYPEHASH + keccak(source) + hash_bytes)
  return keccak(b'\x19\x01' + L1_DOMAIN_SEPARATOR + struct_hash)


SIGNING_KEYS: 'WeakKeyDictionary[LocalAccount, Any]' = WeakKeyDictionary()
"""`coincurve` keys by account, built once and dropped together with the account."""


def sign_digest(wallet: LocalAccount, digest: bytes) -> dict[str, Any]:
  """Sign a 32-byte digest and return Hyperliquid's signature shape, as `sign_inner` does.

  Identical to `eth_account`'s signature over the same digest: both sign with
  libsecp256k1 (RFC 6979 nonces, low `s`). `r`/`s` are `to_hex` of the integers, without
  leading zeros, exactly like `sign_inner`. Without `coincurve` it signs through
  `LocalAccount.unsafe_sign_hash`, which is slower but still skips the typed-data
  encoding.
  """
  if PrivateKey is None:
    signed = wallet.unsafe_sign_hash(Hash32(digest))
    return {'r': to_hex(signed.r), 's': to_hex(signed.s), 'v': signed.v}
  key = SIGNING_KEYS.get(wallet)
  if key is None:
    key = SIGNING_KEYS[wallet] = PrivateKey(bytes(wallet.key))
  signature = key.sign_recoverable(digest, hasher=None)
  return {
    'r': to_hex(int.from_bytes(signature[:32], 'big')),
    's': to_hex(int.from_bytes(signature[32:64], 'big')),
    'v': signature[64] + 27,
  }


def sign_l1_action(
  action: Mapping[str, Any],
  *,
  wallet: LocalAccount,
  vault_address: str | None = None,
  nonce: int,
  expires_after: int | None = None,
  mainnet: bool = True,
) -> dict[str, Any]:
  """Sign an L1 exchange action.

  A plain local account takes the fast path (`l1_digest` + `sign_digest`); anything else,
  such as an account subclass with its own signing, goes through `eth_account`.
  """
  hash_bytes = action_hash(action, vault_address, nonce, expires_after)
  if type(wallet) is LocalAccount:
    return sign_digest(wallet, l1_digest(hash_bytes, mainnet))
  phantom_agent = construct_phantom_agent(hash_bytes, mainnet)
  data = l1_payload(phantom_agent)
  return sign_inner(wallet, data)


def user_signed_payload(
  primary_type: str,
  payload_types: Sequence[Mapping[str, str]],
  action: Mapping[str, Any],
) -> dict[str, Any]:
  """Build an EIP-712 payload for user-signed exchange actions."""
  chain_id = int(str(action['signatureChainId']), 16)
  return {
    'domain': {
      'name': 'HyperliquidSignTransaction',
      'version': '1',
      'chainId': chain_id,
      'verifyingContract': '0x0000000000000000000000000000000000000000',
    },
    'types': {
      primary_type: list(payload_types),
      'EIP712Domain': [
        {'name': 'name', 'type': 'string'},
        {'name': 'version', 'type': 'string'},
        {'name': 'chainId', 'type': 'uint256'},
        {'name': 'verifyingContract', 'type': 'address'},
      ],
    },
    'primaryType': primary_type,
    'message': dict(action),
  }


def sign_user_signed_action(
  action: Mapping[str, Any],
  *,
  wallet: LocalAccount,
  payload_types: Sequence[Mapping[str, str]],
  primary_type: str,
  mainnet: bool,
) -> tuple[dict[str, Any], dict[str, Any]]:
  """Sign a Hyperliquid user-signed action.

  Returns the finalized action -- with `hyperliquidChain` merged in -- alongside the
  signature. Every caller must send this returned action, not its own input `action`,
  as the request body: `hyperliquidChain` is required on the wire, not just inside the
  EIP-712 payload being signed here.
  """
  action = dict(action)
  action['hyperliquidChain'] = 'Mainnet' if mainnet else 'Testnet'
  data = user_signed_payload(primary_type, payload_types, action)
  return action, sign_inner(wallet, data)
