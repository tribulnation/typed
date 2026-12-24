"""Completing signed requests: each function takes a request body as the caller wrote it and
returns it with edgeX's signature fields attached.

Orders, amendments and margin-mode changes are signed with the signer key, transfers and
withdrawals with the wallet key.
"""

from typing_extensions import Any, Awaitable, Callable, Literal
from decimal import ROUND_CEILING, Decimal
import hashlib
import secrets

from eth_account.signers.local import LocalAccount
from eth_utils.crypto import keccak
from typed_core.decimals import plain
from typed_core.util import ceil2tick

from .auth import Credentials
from .context import Market, SigningContext
from .eip712 import (
  AMEND_ORDER,
  LIMIT_ORDER,
  MARGIN_PREFERENCE,
  TRANSFER,
  WITHDRAWAL,
  WITHDRAWAL_DOMAIN,
  Domain,
  Struct,
)
from .endpoint.rpc import SignKind
from .exc import ApiError, BadRequest
from .types import timestamp_millis

HOUR_MS = 60 * 60 * 1000
DAY_MS = 24 * HOUR_MS
ORDER_LIFETIME_MS = 22 * DAY_MS
"""How long an order lives when the caller sets no `expireTime`, as in edgeX's SDK."""
ORDER_SIGNATURE_MARGIN_MS = 8 * DAY_MS
"""How long an order's signature must outlive the order."""
AMEND_LIFETIME_MS = 30 * DAY_MS
TRANSFER_LIFETIME_MS = 10 * DAY_MS
MARGIN_MODE_LIFETIME_MS = 14 * DAY_MS

NO_ADDRESS = '0x' + '0' * 40
"""What a withdrawal without a Privy wallet names as its `privyAddress`."""

TRIGGER_PRICE_TYPES = {'ORACLE_PRICE': 1, 'INDEX_PRICE': 2, 'LAST_PRICE': 3}
"""`triggerPriceType` -> the `uint8` signed for it; `0` when absent."""


def client_id() -> str:
  """A random client id, for a request whose caller gave none."""
  return str(secrets.randbits(63))


def nonce(client_id: str) -> int:
  """The nonce edgeX derives from a client id: the first 32 bits of its SHA-256."""
  return int.from_bytes(hashlib.sha256(client_id.encode()).digest()[:4], 'big')


def signed_price(price: str, resolution: int) -> int:
  """A price in signed units, truncated: some ticks are finer than the units."""
  return int(Decimal(price) * resolution)


def signed_quantity(quantity: str, resolution: int) -> int:
  """A size or an amount in signed units.

  Raises:
    BadRequest: It has more decimals than can be signed, so less would be signed than sent.
  """
  units = Decimal(quantity) * resolution
  if units != int(units):
    raise BadRequest(
      f'{quantity} has too many decimals: the smallest unit is 1/{resolution}'
    )
  return int(units)


def sign_struct(
  key: LocalAccount, *, domain: Domain, struct: Struct, message: dict[str, Any]
) -> str:
  """Sign `message`, returning `r || s || v` in hex without a `0x` prefix."""
  return key.sign_typed_data({**domain}, struct, message).signature.hex()


async def worst_price(
  side: str, market: Market, *, contract_id: str, context: SigningContext
) -> Decimal:
  """The price a market order's signature authorizes, as in edgeX's SDK: ten times the
  oracle price for a buy, one tick for a sell.
  """
  if side == 'BUY':
    return ceil2tick(await context.oracle_price(contract_id) * 10, market.tick_size)
  else:
    return market.tick_size


async def sign_order(
  order: dict[str, Any],
  *,
  parent: dict[str, Any],
  credentials: Credentials,
  context: SigningContext,
) -> dict[str, Any]:
  """Complete and sign an order, or the take-profit or stop-loss leg of one. An order without
  a `price` is a market order. `parent` is the whole request, which names the account and
  the contract.
  """
  key = credentials.require_signer()
  contract_id = parent['contractId']
  market = await context.market(contract_id)
  if (price := order.get('price')) is None:
    limit = await worst_price(
      order['side'], market, contract_id=contract_id, context=context
    )
  else:
    limit = Decimal(price)
  value = limit * Decimal(order['size'])
  fee = (value * market.fee_rate).to_integral_value(ROUND_CEILING)
  expiry = int(order.get('expireTime') or timestamp_millis.now() + ORDER_LIFETIME_MS)
  client_order_id = order.get('clientOrderId') or client_id()
  signature = sign_struct(
    key,
    domain=await context.domain(),
    struct=LIMIT_ORDER,
    message={
      'base': {
        'nonce': nonce(client_order_id),
        'signer': key.address,
        'accountId': int(parent['accountId']),
        'expirationTimestamp': expiry // 1000,
      },
      'amountSynthetic': signed_quantity(order['size'], market.resolution),
      'amountCollateral': int(value * market.quote_resolution),
      'amountFee': int(fee * market.quote_resolution),
      'assetIdSynthetic': int(contract_id),
      'assetIdCollateral': market.quote_id,
      'isBuyingSynthetic': order['side'] == 'BUY',
      'parentOrderHash': bytes(32),
      'subOrderIndex': 0,
    },
  )
  return {
    **order,
    'price': '0' if price is None else price,
    'clientOrderId': client_order_id,
    'expireTime': str(expiry),
    'l2Nonce': str(nonce(client_order_id)),
    'l2Value': plain(value),
    'l2Size': order['size'],
    'l2LimitFee': plain(fee),
    'l2ExpireTime': str(expiry + ORDER_SIGNATURE_MARGIN_MS),
    'l2Signature': signature,
  }


async def prepare_order(
  body: dict[str, Any], credentials: Credentials, context: SigningContext
) -> dict[str, Any]:
  """Sign an order and each take-profit or stop-loss leg it opens with."""
  if body['type'].endswith('MARKET'):
    body = {**body, 'timeInForce': 'IMMEDIATE_OR_CANCEL'}
  result = await sign_order(body, parent=body, credentials=credentials, context=context)
  for leg, flag in (('openTp', 'isSetOpenTp'), ('openSl', 'isSetOpenSl')):
    if leg in body:
      signed = await sign_order(
        body[leg], parent=body, credentials=credentials, context=context
      )
      result |= {flag: True, leg: signed}
  return result


async def sign_amendment(
  body: dict[str, Any],
  *,
  operation: Literal[1, 2],
  price: str,
  credentials: Credentials,
  context: SigningContext,
) -> dict[str, Any]:
  """Complete and sign an amendment (`operation` 1) or a chase (2) of an open order."""
  key = credentials.require_signer()
  order = await context.order_key(body['orderId'], account_id=body['accountId'])
  market = await context.market(order['contractId'])
  request_id = body.get('clientRequestId') or client_id()
  expiry = timestamp_millis.now() + AMEND_LIFETIME_MS
  signature = sign_struct(
    key,
    domain=await context.domain(),
    struct=AMEND_ORDER,
    message={
      'accountId': int(body['accountId']),
      'orderId': int(body['orderId']),
      'orderHash': order['orderHash'],
      'clientRequestIdHash': keccak(text=request_id),
      'operation': operation,
      'price': signed_price(price, market.quote_resolution),
      'size': signed_quantity(body.get('size', '0'), market.resolution),
      'triggerPrice': signed_price(
        body.get('triggerPrice', '0'), market.quote_resolution
      ),
      'triggerPriceType': TRIGGER_PRICE_TYPES[body['triggerPriceType']]
      if 'triggerPriceType' in body
      else 0,
      'nonce': nonce(request_id),
      'expirationTimestamp': expiry // 1000,
      'signer': key.address,
    },
  )
  return {
    **body,
    'clientRequestId': request_id,
    'l2Nonce': str(nonce(request_id)),
    'l2ExpireTime': str(expiry),
    'l2Signature': f'0x{signature}',
    'l2OrderHash': order['orderHash'],
  }


async def prepare_amend(
  body: dict[str, Any], credentials: Credentials, context: SigningContext
) -> dict[str, Any]:
  """Sign an amendment of an open order."""
  return await sign_amendment(
    body,
    operation=1,
    price=body.get('price', '0'),
    credentials=credentials,
    context=context,
  )


async def prepare_chase(
  body: dict[str, Any], credentials: Credentials, context: SigningContext
) -> dict[str, Any]:
  """Sign a chase of an open order, bounded by `l2PriceBound`."""
  return await sign_amendment(
    body,
    operation=2,
    price=body['l2PriceBound'],
    credentials=credentials,
    context=context,
  )


async def prepare_margin_mode(
  body: dict[str, Any], credentials: Credentials, context: SigningContext
) -> dict[str, Any]:
  """Sign a margin-mode change. Its signature expires 14 days after the next full hour."""
  key = credentials.require_signer()
  l2_nonce = nonce(client_id())
  signature = sign_struct(
    key,
    domain=await context.domain(),
    struct=MARGIN_PREFERENCE,
    message={
      'accountId': int(body['accountId']),
      'assetId': int(body['contractId']),
      'marginMode': int(body['marginMode']),
      'nonce': l2_nonce,
      'signer': key.address,
    },
  )
  next_hour = -(-timestamp_millis.now() // HOUR_MS) * HOUR_MS
  return {
    **body,
    'l2Nonce': str(l2_nonce),
    'l2ExpireTime': str(next_hour + MARGIN_MODE_LIFETIME_MS),
    'signer': key.address,
    'l2Signature': signature,
  }


async def prepare_transfer(
  body: dict[str, Any], credentials: Credentials, context: SigningContext
) -> dict[str, Any]:
  """Sign a transfer to another edgeX account."""
  key = credentials.require_wallet()
  transfer_id = body.get('clientTransferId') or client_id()
  expiry = timestamp_millis.now() + TRANSFER_LIFETIME_MS
  resolution = await context.coin_resolution(body['coinId'])
  signature = sign_struct(
    key,
    domain=await context.domain(),
    struct=TRANSFER,
    message={
      'from': int(body['accountId']),
      'to': int(body['receiverAccountId']),
      'assetId': int(body['coinId']),
      'amount': signed_quantity(body['amount'], resolution),
      'nonce': nonce(transfer_id),
      'deadline': expiry // 1000,
      'signer': key.address,
    },
  )
  return {
    **body,
    'clientTransferId': transfer_id,
    'l2Nonce': str(nonce(transfer_id)),
    'l2ExpireTime': str(expiry),
    'l2Signature': signature,
  }


async def prepare_withdrawal(
  body: dict[str, Any], credentials: Credentials, context: SigningContext
) -> dict[str, Any]:
  """Sign the payload edgeX builds for a withdrawal, once it matches the request.

  Raises:
    ApiError: The payload describes a different withdrawal.
  """
  key = credentials.require_wallet()
  attempt = {'privyAddress': NO_ADDRESS, **body['attempt']}
  message = await context.withdrawal_message(attempt)
  for field in WITHDRAWAL['AssetFlowAttempt']:
    name = field['name']
    # `userId` is edgeX's own, so there is nothing to compare it with.
    if (
      name != 'userId'
      and str(message.get(name)).lower() != str(attempt.get(name)).lower()
    ):
      raise ApiError(f'edgeX returned a different withdrawal to sign: {name!r} differs')
  signed = key.sign_typed_data(WITHDRAWAL_DOMAIN, WITHDRAWAL, message)
  return {**body, 'attempt': attempt, 'userSignature': f'0x{signed.signature.hex()}'}


PREPARERS: dict[
  SignKind,
  Callable[[dict[str, Any], Credentials, SigningContext], Awaitable[dict[str, Any]]],
] = {
  'order': prepare_order,
  'amend': prepare_amend,
  'chase': prepare_chase,
  'margin_mode': prepare_margin_mode,
  'transfer': prepare_transfer,
  'withdrawal': prepare_withdrawal,
}
"""The function that completes and signs each kind of request."""
