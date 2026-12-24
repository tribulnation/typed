"""The EIP-712 structs and domains edgeX signatures cover."""

from typing_extensions import TypedDict


class Field(TypedDict):
  """One member of an EIP-712 struct type."""

  name: str
  type: str


class Domain(TypedDict):
  """The EIP-712 domain of every signature but a withdrawal's."""

  name: str
  version: str
  chainId: int
  verifyingContract: str


Struct = dict[str, list[Field]]
"""A struct type with the ones it nests."""

LIMIT_ORDER: Struct = {
  'OrderBase': [
    {'name': 'nonce', 'type': 'uint256'},
    {'name': 'signer', 'type': 'address'},
    {'name': 'accountId', 'type': 'uint64'},
    {'name': 'expirationTimestamp', 'type': 'uint256'},
  ],
  'LimitOrderParams': [
    {'name': 'base', 'type': 'OrderBase'},
    {'name': 'amountSynthetic', 'type': 'int256'},
    {'name': 'amountCollateral', 'type': 'int256'},
    {'name': 'amountFee', 'type': 'uint256'},
    {'name': 'assetIdSynthetic', 'type': 'uint64'},
    {'name': 'assetIdCollateral', 'type': 'uint64'},
    {'name': 'isBuyingSynthetic', 'type': 'bool'},
    {'name': 'parentOrderHash', 'type': 'bytes32'},
    {'name': 'subOrderIndex', 'type': 'uint256'},
  ],
}

AMEND_ORDER: Struct = {
  'AmendOrderParams': [
    {'name': 'accountId', 'type': 'uint64'},
    {'name': 'orderId', 'type': 'uint64'},
    {'name': 'orderHash', 'type': 'bytes32'},
    {'name': 'clientRequestIdHash', 'type': 'bytes32'},
    {'name': 'operation', 'type': 'uint8'},
    {'name': 'price', 'type': 'int256'},
    {'name': 'size', 'type': 'int256'},
    {'name': 'triggerPrice', 'type': 'int256'},
    {'name': 'triggerPriceType', 'type': 'uint8'},
    {'name': 'nonce', 'type': 'uint256'},
    {'name': 'expirationTimestamp', 'type': 'uint256'},
    {'name': 'signer', 'type': 'address'},
  ],
}

MARGIN_PREFERENCE: Struct = {
  'SetMarginPreferenceParams': [
    {'name': 'accountId', 'type': 'uint64'},
    {'name': 'assetId', 'type': 'uint64'},
    {'name': 'marginMode', 'type': 'uint8'},
    {'name': 'nonce', 'type': 'uint256'},
    {'name': 'signer', 'type': 'address'},
  ],
}

TRANSFER: Struct = {
  'TransferParams': [
    {'name': 'from', 'type': 'uint64'},
    {'name': 'to', 'type': 'uint64'},
    {'name': 'assetId', 'type': 'uint64'},
    {'name': 'amount', 'type': 'int256'},
    {'name': 'nonce', 'type': 'uint256'},
    {'name': 'deadline', 'type': 'uint256'},
    {'name': 'signer', 'type': 'address'},
  ],
}

WITHDRAWAL: Struct = {
  'AssetFlowAttempt': [
    {'name': 'userId', 'type': 'string'},
    {'name': 'userAddress', 'type': 'address'},
    {'name': 'privyAddress', 'type': 'address'},
    {'name': 'source', 'type': 'string'},
    {'name': 'sourceAccount', 'type': 'string'},
    {'name': 'tokenAddress', 'type': 'string'},
    {'name': 'amount', 'type': 'string'},
    {'name': 'fee', 'type': 'string'},
    {'name': 'destination', 'type': 'string'},
    {'name': 'destinationAccount', 'type': 'string'},
    {'name': 'clientWithdrawId', 'type': 'string'},
    {'name': 'expireTime', 'type': 'string'},
  ],
}
WITHDRAWAL_DOMAIN = {
  'name': 'edgeX Asset Flow',
  'version': '1',
  'verifyingContract': '0x000000000000000000000000000000000000eD9E',
}
"""The same on every chain."""
