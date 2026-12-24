"""What signing reads from edgeX: contract parameters, prices and orders."""

from typing_extensions import Any, TypedDict
from dataclasses import dataclass, field
from decimal import Decimal
import asyncio
import json

from typed_core.validation import validator

from .eip712 import Domain
from .endpoint.rpc import RpcClient
from .exc import BadRequest


@dataclass(frozen=True, kw_only=True)
class Market:
  """What signing an order needs to know about its contract."""

  resolution: int
  """Signed units per unit of size."""
  tick_size: Decimal
  fee_rate: Decimal
  """The higher of the default maker and taker rates: the fee an order authorizes."""
  quote_id: int
  quote_resolution: int
  """Signed units per unit of the quote coin."""


class OrderKey(TypedDict):
  """What signing an amendment needs to know about the order it changes."""

  contractId: str
  orderHash: str


class GlobalWire(TypedDict):
  """`global` of `getMetaData`, as signing reads it."""

  nativeChainId: str
  contractAddress: str


class CoinWire(TypedDict):
  """A coin of `getMetaData`, as signing reads it."""

  coinId: str
  resolution: str | None
  """Decimal or `0x` hex; `None` for a coin that is not collateral."""


class ContractWire(TypedDict):
  """A contract of `getMetaData`, as signing reads it."""

  contractId: str
  quoteCoinId: str
  resolution: str
  tickSize: Decimal
  defaultMakerFeeRate: Decimal
  defaultTakerFeeRate: Decimal


# `global` is a Python keyword, so this one needs the functional form.
MetadataWire = TypedDict(
  'MetadataWire',
  {
    'global': GlobalWire,
    'coinList': list[CoinWire],
    'contractList': list[ContractWire],
  },
)
"""`getMetaData`, as signing reads it."""


class TickerWire(TypedDict):
  """A row of `getTicker`, as signing reads it."""

  oraclePrice: Decimal


class WithdrawalData(TypedDict):
  """`getEIP712Data`, as signing reads it."""

  messageJson: str
  """The message, as a JSON object in a string."""


@dataclass(kw_only=True)
class SigningContext:
  """Looks up what signing needs. The venue's metadata is fetched on first use and kept."""

  client: RpcClient
  metadata: MetadataWire | None = field(default=None, init=False, repr=False)
  lock: asyncio.Lock = field(default_factory=asyncio.Lock, init=False, repr=False)
  """Held while the metadata is first fetched."""

  async def fetch_metadata(self) -> MetadataWire:
    """Fetch the venue's metadata and keep it."""
    metadata = await self.client.request(
      'GET',
      '/api/v2/public/meta/getMetaData',
      {},
      meta={},
      validator=validator(MetadataWire),
      validate=True,
    )
    self.metadata = metadata
    return metadata

  async def load_metadata(self) -> MetadataWire:
    """The venue's metadata, fetched once however many calls need it first."""
    async with self.lock:
      return self.metadata or await self.fetch_metadata()

  async def domain(self) -> Domain:
    """edgeX's EIP-712 domain."""
    venue = (await self.load_metadata())['global']
    return {
      'name': 'EdgeX',
      'version': '1',
      'chainId': int(venue['nativeChainId'], 0),
      'verifyingContract': venue['contractAddress'],
    }

  async def market(self, contract_id: str) -> Market:
    """A contract's signing parameters; an unknown one refreshes the metadata once, since it
    may be newly listed.

    Raises:
      BadRequest: edgeX does not list the contract.
    """
    metadata = await self.load_metadata()
    contract = find_contract(metadata, contract_id) or find_contract(
      await self.fetch_metadata(), contract_id
    )
    if contract is None:
      raise BadRequest(f'Unknown contract {contract_id!r}')
    return Market(
      resolution=int(contract['resolution'], 0),
      tick_size=contract['tickSize'],
      fee_rate=max(contract['defaultMakerFeeRate'], contract['defaultTakerFeeRate']),
      quote_id=int(contract['quoteCoinId']),
      quote_resolution=await self.coin_resolution(contract['quoteCoinId']),
    )

  async def coin_resolution(self, coin_id: str) -> int:
    """Signed units per unit of a coin.

    Raises:
      BadRequest: edgeX does not list the coin as collateral.
    """
    metadata = await self.load_metadata()
    for coin in metadata['coinList']:
      if coin['coinId'] == coin_id and coin['resolution'] is not None:
        return int(coin['resolution'], 0)
    raise BadRequest(f'Unknown collateral coin {coin_id!r}')

  async def oracle_price(self, contract_id: str) -> Decimal:
    """A contract's current oracle price."""
    rows = await self.client.request(
      'GET',
      '/api/v2/public/quote/getTicker',
      {'contractId': contract_id},
      meta={},
      validator=validator(list[TickerWire]),
      validate=True,
    )
    if not rows:
      raise BadRequest(f'No ticker for contract {contract_id!r}')
    return rows[0]['oraclePrice']

  async def order_key(self, order_id: str, *, account_id: str) -> OrderKey:
    """An open order's contract and hash.

    Raises:
      BadRequest: edgeX does not know the order.
    """
    rows = await self.client.request(
      'GET',
      '/api/v2/private/order/getOrderById',
      {'accountId': account_id, 'orderIdList': [order_id]},
      meta={'auth': 'account'},
      validator=validator(list[OrderKey]),
      validate=True,
    )
    if not rows:
      raise BadRequest(f'Unknown order {order_id!r}')
    return rows[0]

  async def withdrawal_message(self, attempt: dict[str, Any]) -> dict[str, Any]:
    """The message edgeX expects signed for a withdrawal."""
    data = await self.client.request(
      'POST',
      '/api/v1/private/unified-asset/getEIP712Data',
      {'attempt': attempt},
      meta={'auth': 'user'},
      validator=validator(WithdrawalData),
      validate=True,
    )
    return json.loads(data['messageJson'])


def find_contract(metadata: MetadataWire, contract_id: str) -> ContractWire | None:
  """A contract's metadata row, if edgeX lists it."""
  for contract in metadata['contractList']:
    if contract['contractId'] == contract_id:
      return contract
