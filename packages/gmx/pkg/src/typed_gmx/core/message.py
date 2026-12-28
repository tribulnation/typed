"""GMX's signed messages (EIP-712): their shapes, how they are hashed, and how `submit` takes
them. All of it is written down here, and none of it is read from a reply.

References:
  - [Relay routers](https://docs.gmx.io/docs/api/contracts/delegated-trading/#gelato-relay-routers)
  - [Official SDK, `utils/express`](https://github.com/gmx-io/gmx-interface/tree/master/sdk/src/utils/express)
"""

from typing_extensions import Any, Mapping, NotRequired, Sequence, TypedDict
from datetime import datetime, timedelta, timezone
import re
import secrets

from eth_account.signers.local import LocalAccount
from eth_utils.crypto import keccak

from typed_gmx.contracts.exchange_router.update_order import Request as UpdateOrder
from typed_gmx.schemas import CreateOrderParams, SubaccountApproval

from .abi import decode_result, encode_params, parse_params
from .chains import Deployment
from .exc import BadRequest, LogicError
from .types import timestamp_seconds
from .wire import dump_request, integers_as_strings

ZERO_BYTES32 = '0x' + '00' * 32

LIFETIME = timedelta(hours=1)
"""From now to the default deadline, the same as GMX's own."""

ORDER_ACTION = '0x2a0791687fd34f2095c484a9fa4e25057d3ef79a97fcd8c61436047a7bdf4cbe'
"""The contracts' `SUBACCOUNT_ORDER_ACTION`: what an approval allows."""

MARKER = re.compile(rb'(gmxo:1:\d+:[0-9a-fA-F]{4}:0[01]:[01]:)[01]\0*')
"""GMX's own entry in an order's `dataList`: `gmxo:<version>:<TWAP parts>:<TWAP id>:<from the
API>:<is JIT>:<is express>`, padded to 32 bytes. See `order_data`."""

ADDRESSES = (
  'address receiver, address cancellationReceiver, address callbackContract, '
  'address uiFeeReceiver, address market, address initialCollateralToken, '
  'address[] swapPath'
)
NUMBERS = (
  'uint256 sizeDeltaUsd, uint256 initialCollateralDeltaAmount, uint256 triggerPrice, '
  'uint256 acceptablePrice, uint256 executionFee, uint256 callbackGasLimit, '
  'uint256 minOutputAmount, uint256 validFromTime'
)
ORDER = (
  'uint256 orderType, uint256 decreasePositionSwapType, bool isLong, '
  'bool shouldUnwrapNativeToken, bool autoCancel, bytes32 referralCode, '
  'bytes32[] dataList'
)
UPDATE = (
  'bytes32 key, uint256 sizeDeltaUsd, uint256 acceptablePrice, uint256 triggerPrice, '
  'uint256 minOutputAmount, uint256 validFromTime, uint256 decreasePositionSwapType, '
  'bool autoCancel, uint256 executionFeeIncrease'
)
BATCH = (
  f'(({ADDRESSES}) addresses, ({NUMBERS}) numbers, {ORDER})[] createOrderParamsList, '
  f'({UPDATE})[] updateOrderParamsList, bytes32[] cancelOrderKeys'
)
RELAY = (
  '(address[] tokens, address[] providers, bytes[] data) oracleParams, '
  '(address[] sendTokens, uint256[] sendAmounts, address[] externalCallTargets, '
  'bytes[] externalCallDataList, address[] refundTokens, address[] refundReceivers) '
  'externalCalls, '
  '(address owner, address spender, uint256 value, uint256 deadline, uint8 v, '
  'bytes32 r, bytes32 s, address token)[] tokenPermits, '
  '(address feeToken, uint256 feeAmount, address[] feeSwapPath) fee, '
  'uint256 userNonce, uint256 deadline, uint256 desChainId, '
  'bytes32 eip6492SignatureWrapperHash'
)
APPROVAL = (
  'address subaccount, bool shouldAdd, uint256 expiresAt, uint256 maxAllowedCount, '
  'bytes32 actionType, uint256 nonce, uint256 desChainId, uint256 deadline, '
  'bytes32 integrationId, uint256 revocationCounter, bytes32 eip6492SignatureWrapperHash'
)

BATCH_TYPES = {
  'Batch': (
    'address account, CreateOrderParams[] createOrderParamsList, '
    'UpdateOrderParams[] updateOrderParamsList, bytes32[] cancelOrderKeys, '
    'bytes32 relayParams, bytes32 subaccountApproval'
  ),
  'CreateOrderParams': (
    f'CreateOrderAddresses addresses, CreateOrderNumbers numbers, {ORDER}'
  ),
  'CreateOrderAddresses': ADDRESSES,
  'CreateOrderNumbers': NUMBERS,
  'UpdateOrderParams': UPDATE,
}
APPROVAL_TYPES = {'SubaccountApproval': f'address account, {APPROVAL}'}


class OrderEdit(UpdateOrder):
  """An open order's new values. All of them replace the old ones, but a delayed edit cannot
  change `autoCancel`: pass its current value."""

  executionFeeIncrease: int
  """Execution fee to add, in wei. A delayed edit pays its keeper from the order's fee, so add
  at least that; an order that GMX froze has no fee left and needs a whole one."""


class Batch(TypedDict, total=False):
  """What one signature does: any mix of new orders, edits and cancels, all or nothing."""

  createOrderParamsList: list[CreateOrderParams]
  """New orders."""
  updateOrderParamsList: list[OrderEdit]
  """Edits."""
  cancelOrderKeys: list[str]
  """Keys of the orders to cancel."""


class RelayFee(TypedDict):
  """What the account pays for the relay and for every execution fee of the batch."""

  feeToken: str
  """Address of the token to pay with."""
  feeAmount: int
  """Amount, in the token's smallest unit."""
  feeSwapPath: list[str]
  """Markets to swap it through, to the wrapped native token. Empty when it is that token."""


class Delegation(TypedDict):
  """The account that a subaccount signs for."""

  account: str
  """Its address."""
  approval: NotRequired[SubaccountApproval]
  """Its approval from `sign_approval`, for its first new order: GMX refuses one that comes with
  a delayed edit or cancel. Leave it out once that order is on chain."""


def empty_approval(subaccount: str, *, chain_id: int) -> SubaccountApproval:
  """What a subaccount sends once it is approved on chain: without a signature, the contracts
  use the approval they hold. They refuse the signed one a second time.

  References:
    - [`@gmx-io/sdk/utils/subaccount/getEmptySubaccountApproval`](https://github.com/gmx-io/gmx-interface/blob/master/sdk/src/utils/subaccount/getEmptySubaccountApproval.ts)
  """
  return {
    'subaccount': subaccount,
    'shouldAdd': True,
    'expiresAt': 0,
    'maxAllowedCount': 0,
    'actionType': ORDER_ACTION,
    'nonce': 0,
    'desChainId': chain_id,
    'deadline': 0,
    'integrationId': ZERO_BYTES32,
    'revocationCounter': 0,
    'eip6492SignatureWrapperHash': ZERO_BYTES32,
    'signature': '0x',
  }


def exact(params: str, values: Mapping[str, Any]) -> Any:
  """`values` as the contracts will read them. What does not fit raises `BadRequest`."""
  return decode_result(params, encode_params(params, values))


def abi_hash(params: str, values: Mapping[str, Any]) -> str:
  """Keccak of the ABI encoding of `values`."""
  return '0x' + keccak(encode_params(params, values)).hex()


def relay_router(deployment: Deployment, *, delayed: bool, subaccount: bool) -> str:
  """The contract that a signature is for.

  Raises:
    LogicError: The chain does not have it: MegaETH delays no change.
  """
  name = 'GelatoRelayOrderChangeRouter' if delayed else 'GelatoRelayRouter'
  if subaccount:
    name = f'Subaccount{name}'
  if (address := deployment.contracts.get(name)) is None:
    raise LogicError(f'GMX has no {name} on this chain')
  return address


def sign_message(
  account: LocalAccount,
  message: Mapping[str, Any],
  *,
  types: Mapping[str, str],
  chain_id: int,
  contract: str,
) -> str:
  """Sign `message` for one of GMX's relay contracts, as `0x`-prefixed hex."""
  fields: dict[str, Sequence[Mapping[str, str]]] = {
    name: [{'name': param.name, 'type': param.type} for param in parse_params(params)]
    for name, params in types.items()
  }
  signed = account.sign_typed_data(
    domain_data={
      'name': 'GmxBaseGelatoRelayRouter',
      'version': '1',
      'chainId': chain_id,
      'verifyingContract': contract,
    },
    message_types=fields,
    message_data=dict(message),
  )
  return '0x' + signed.signature.hex().removeprefix('0x')


def bytes32(data: bytes) -> str:
  """`data` padded on the right, as `0x`-prefixed hex."""
  return '0x' + data.ljust(32, b'\0').hex()


def order_data(entries: list[str], request_id: str) -> list[str]:
  """A new order's `dataList`, with the two entries of every `express` order.

  - The marker of `MARKER`. GMX takes the order from `submit`, sets the marker's last field
    to 1, or adds `gmxo:1:0:0000:00:0:1` when there is none, and checks the signature over
    that. So the same is signed here, or GMX refuses the order. The parts of a TWAP bring
    their own marker, which is what groups them.
  - `apisdk` and the request id, by which `status` finds the order on chain.

  References:
    - [`setOrderDataListMetadataIsExpress` in `@gmx-io/sdk/utils/twap/uiFeeReceiver`](https://github.com/gmx-io/gmx-interface/blob/master/sdk/src/utils/twap/uiFeeReceiver.ts)
    - [`apisdk`, in that file's tests](https://github.com/gmx-io/gmx-interface/blob/master/sdk/src/utils/__tests__/uiFeeReceiver.spec.ts)
  """
  data = [bytes32(b'apisdk' + bytes.fromhex(request_id))]
  marked = False
  for entry in entries:
    raw = bytes.fromhex(entry[2:])
    if (marker := MARKER.fullmatch(raw)) is not None:
      data.append(bytes32(marker[1] + b'1'))
      marked = True
    elif not raw.startswith(b'apisdk'):
      data.append(entry)
  return data if marked else [*data, bytes32(b'gmxo:1:0:0000:00:0:1')]


def order_payload(values: Mapping[str, Any]) -> dict[str, Any]:
  """An order as `submit` takes it: amounts as strings, and the two enums as numbers."""
  enums = {
    k: values[k] for k in ('orderType', 'decreasePositionSwapType') if k in values
  }
  return {**integers_as_strings(values), **enums}


def batch_params(values: Mapping[str, Any], *, delayed: bool) -> dict[str, Any]:
  """A batch as `submit` takes it.

  `isDelayedOrderChange` is not in GMX's OpenAPI files: it comes from its SDK. It tells GMX
  which contract the signature is for: without it, GMX checks a delayed change against the
  normal relay router and refuses it.

  References:
    - [`buildBatchOrderCalldata` and `getBatchParamsLists` in `@gmx-io/sdk/utils/express`](https://github.com/gmx-io/gmx-interface/blob/master/sdk/src/utils/express/utils/batchOrderUtils.ts)
    - [The same flag in `@gmx-io/sdk/utils/orderTransactions`](https://github.com/gmx-io/gmx-interface/blob/master/sdk/src/utils/orderTransactions/utils.ts)
  """
  edits: list[Any] = []
  for edit in values['updateOrderParamsList']:
    payload = order_payload(edit)
    # The API's names for two of the message's fields.
    payload['orderKey'] = payload.pop('key')
    payload['executionFeeTopUp'] = payload.pop('executionFeeIncrease')
    edits.append({'updatePayload': payload})
  creates = values['createOrderParamsList']
  params: dict[str, Any] = {
    'createOrderParams': [{'orderPayload': order_payload(order)} for order in creates],
    'updateOrderParams': edits,
    'cancelOrderParams': [{'orderKey': key} for key in values['cancelOrderKeys']],
  }
  if delayed:
    params['isDelayedOrderChange'] = True
  return params


def batch_message(batch: Batch, request_id: str) -> dict[str, Any]:
  """The batch part of the message to sign.

  Raises:
    BadRequest: It is empty, or a value does not fit its type.
  """
  if re.fullmatch('[0-9a-f]{32}', request_id) is None:
    raise BadRequest(f'Not signed: request_id {request_id!r} is not 32 hex digits')
  empty = {
    'createOrderParamsList': [],
    'updateOrderParamsList': [],
    'cancelOrderKeys': [],
  }
  values = exact(BATCH, {**empty, **dump_request(batch, Batch)})
  if values == empty:
    raise BadRequest('Not signed: the batch is empty')
  for order in values['createOrderParamsList']:
    order['dataList'] = order_data(order['dataList'], request_id)
  return values


def relay_params(
  deployment: Deployment,
  *,
  fee: RelayFee,
  oracle_tokens: list[str],
  deadline: datetime | None,
  nonce: int | None,
) -> dict[str, Any]:
  """The part of the message that is signed as a hash."""
  if deadline is None:
    deadline = datetime.now(timezone.utc) + LIFETIME
  provider = deployment.contracts['ChainlinkPriceFeedProvider']
  params = {
    'oracleParams': {
      'tokens': oracle_tokens,
      'providers': [provider for _ in oracle_tokens],
      'data': ['0x' for _ in oracle_tokens],
    },
    # Always empty: these call other contracts, and let them spend the account's tokens.
    'externalCalls': {
      'sendTokens': [],
      'sendAmounts': [],
      'externalCallTargets': [],
      'externalCallDataList': [],
      'refundTokens': [],
      'refundReceivers': [],
    },
    'tokenPermits': [],
    'fee': dump_request(fee, RelayFee),
    'userNonce': secrets.randbits(64) if nonce is None else nonce,
    'deadline': timestamp_seconds.dump(deadline),
    'desChainId': deployment.chain_id,
    'eip6492SignatureWrapperHash': ZERO_BYTES32,
  }
  return exact(RELAY, params)
