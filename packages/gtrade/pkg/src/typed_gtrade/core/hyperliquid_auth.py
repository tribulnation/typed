"""Signing for the Hyperliquid-compatible API, exactly as Hyperliquid's own SDK signs.

Two schemes, chosen by the action's `type`: approvals are signed as readable EIP-712
structs (`USER_SIGNED_ACTIONS`); every other action is hashed (`action_hash`) and the hash
signed.

References:
  - [Hyperliquid compatibility](https://docs.gains.trade/developer/trading-api/hyperliquid-compatibility)
  - [Hyperliquid's Python SDK](https://github.com/hyperliquid-dex/hyperliquid-python-sdk/blob/master/hyperliquid/utils/signing.py)
"""

from typing_extensions import Any, Mapping, TypedDict
from dataclasses import dataclass, field
import time

from eth_account.signers.local import LocalAccount
from eth_utils.conversions import to_hex
from eth_utils.crypto import keccak
import msgpack

from .auth import EIP712_DOMAIN_FIELDS

ZERO_ADDRESS = '0x0000000000000000000000000000000000000000'

USER_SIGNED_ACTIONS = {
  'approveAgent': (
    'HyperliquidTransaction:ApproveAgent',
    [
      {'name': 'hyperliquidChain', 'type': 'string'},
      {'name': 'agentAddress', 'type': 'address'},
      {'name': 'agentName', 'type': 'string'},
      {'name': 'nonce', 'type': 'uint64'},
    ],
  ),
  'approveBuilderFee': (
    'HyperliquidTransaction:ApproveBuilderFee',
    [
      {'name': 'hyperliquidChain', 'type': 'string'},
      {'name': 'maxFeeRate', 'type': 'string'},
      {'name': 'builder', 'type': 'address'},
      {'name': 'nonce', 'type': 'uint64'},
    ],
  ),
}
"""EIP-712 primary type and fields of each action signed as a readable struct."""


class Signature(TypedDict):
  """An ECDSA signature, as Hyperliquid spells it."""

  r: str
  s: str
  v: int


class SignedAction(TypedDict):
  """The body of one `POST /exchange`."""

  action: dict[str, Any]
  nonce: int
  """Epoch milliseconds, unique per signer."""
  signature: Signature
  expiresAfter: int | None
  """Epoch milliseconds after which the action is rejected."""


def action_hash(
  action: Mapping[str, Any], *, nonce: int, expires_after: int | None
) -> bytes:
  """The hash an ordinary action is signed by: its msgpack encoding in key order, the
  nonce, an empty vault marker and the expiry, if any."""
  data = msgpack.Packer().pack(action) + nonce.to_bytes(8, 'big') + b'\x00'
  if expires_after is not None:
    data += b'\x00' + expires_after.to_bytes(8, 'big')
  return keccak(data)


def action_typed_data(hash: bytes, *, testnet: bool) -> dict[str, Any]:
  """The EIP-712 document an ordinary action's hash is signed in."""
  return {
    'types': {
      'EIP712Domain': EIP712_DOMAIN_FIELDS,
      'Agent': [
        {'name': 'source', 'type': 'string'},
        {'name': 'connectionId', 'type': 'bytes32'},
      ],
    },
    'primaryType': 'Agent',
    'domain': {
      'name': 'Exchange',
      'version': '1',
      'chainId': 1337,
      'verifyingContract': ZERO_ADDRESS,
    },
    'message': {'source': 'b' if testnet else 'a', 'connectionId': hash},
  }


def user_signed_typed_data(action: Mapping[str, Any]) -> dict[str, Any]:
  """The EIP-712 document an action of `USER_SIGNED_ACTIONS` is signed as; an omitted
  field (an unnamed agent's `agentName`) is signed as the empty string."""
  primary_type, fields = USER_SIGNED_ACTIONS[action['type']]
  return {
    'types': {'EIP712Domain': EIP712_DOMAIN_FIELDS, primary_type: fields},
    'primaryType': primary_type,
    'domain': {
      'name': 'HyperliquidSignTransaction',
      'version': '1',
      'chainId': int(action['signatureChainId'], 16),
      'verifyingContract': ZERO_ADDRESS,
    },
    'message': {field['name']: action.get(field['name'], '') for field in fields},
  }


@dataclass(kw_only=True)
class ActionSigner:
  """Signs exchange actions with one wallet, for one chain."""

  account: LocalAccount = field(repr=False)
  chain_id: int
  testnet: bool
  last_nonce: int = field(default=0, init=False, repr=False)

  def next_nonce(self) -> int:
    """The current time in epoch milliseconds, bumped past every nonce issued before."""
    self.last_nonce = max(int(time.time() * 1000), self.last_nonce + 1)
    return self.last_nonce

  def sign(
    self, action: Mapping[str, Any], *, expires_after: int | None = None
  ) -> SignedAction:
    """Sign one action under a fresh nonce.

    Args:
      action: The wire action, `type` first.
      expires_after: Epoch milliseconds after which the venue rejects it.
    """
    nonce = self.next_nonce()
    if action['type'] in USER_SIGNED_ACTIONS:
      action = {
        **action,
        'hyperliquidChain': 'Testnet' if self.testnet else 'Mainnet',
        'signatureChainId': hex(self.chain_id),
        'nonce': nonce,
      }
      data = user_signed_typed_data(action)
    else:
      hash = action_hash(action, nonce=nonce, expires_after=expires_after)
      data = action_typed_data(hash, testnet=self.testnet)
    signed = self.account.sign_typed_data(full_message=data)
    return {
      'action': dict(action),
      'nonce': nonce,
      'signature': {'r': to_hex(signed.r), 's': to_hex(signed.s), 'v': signed.v},
      'expiresAfter': expires_after,
    }
