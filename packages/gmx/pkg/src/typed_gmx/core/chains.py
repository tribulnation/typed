"""The chains GMX v2 runs on: their hosts, chain ids and contract addresses."""

from typing_extensions import Literal, Mapping, TypeAliasType
from dataclasses import dataclass

Chain = TypeAliasType(
  'Chain', Literal['arbitrum', 'avalanche', 'megaeth', 'arbitrum-sepolia']
)
"""A GMX v2 deployment, named as in its API host."""

INDEXER_URL = 'https://gmx-io-628c7d7.dedicated.hyperindex.xyz/v1/graphql'
"""One indexer serves every mainnet, told apart by the `chainId` of each row."""
TESTNET_INDEXER_URL = 'https://gmx-io-70b6f8d.dedicated.hyperindex.xyz/v1/graphql'


@dataclass(frozen=True, kw_only=True)
class Deployment:
  """One chain's deployment."""

  chain_id: int
  api_url: str
  """GMX API host. Its `gmxapi.ai` peer keeps separate order records, so it is never
  tried in its place."""
  oracle_url: str
  indexer_url: str
  stream_url: str | None = None
  """`None` where GMX serves no stream."""
  contracts: Mapping[str, str]
  """Checksummed addresses by the name GMX's docs give each contract. Orders are signed for
  these: never fill the table from an API reply."""
  priority_fee: int = 0
  """The tip of a transaction, in wei of the native token per unit of gas. Avalanche's nodes
  refuse one without any; Arbitrum and MegaETH mine it. It counts towards the lowest
  execution fee that GMX accepts, so keep it small."""


DEPLOYMENTS: dict[Chain, Deployment] = {
  'arbitrum': Deployment(
    chain_id=42161,
    api_url='https://arbitrum.gmxapi.io',
    oracle_url='https://arbitrum-api.gmxinfra.io',
    indexer_url=INDEXER_URL,
    stream_url='wss://arbitrum.gmxapi.io/v1/stream',
    contracts={
      'DataStore': '0xFD70de6b91282D8017aA4E741e9Ae325CAb992d8',
      'ReferralStorage': '0xe6fab3F0c7199b0d34d7FbE83394fc0e0D06e99d',
      'Reader': '0xAda708aFf0f1D784D28cd8Ff4d6D977fF9599e5D',
      'GlvReader': '0x51fe0b7919e1208a717E9B16a097C1C3D70eFbf6',
      'Router': '0x7452c558d45f8afC8c83dAe62C3f8A5BE19c71f6',
      'ExchangeRouter': '0x6776c2b52179BC737193DE3bc75262681006AA27',
      'OrderChangeRouter': '0x2b5aE23eD0C1f8900BfeB7FB18eCD2cBcC9bA25b',
      'GlvRouter': '0x321EB66dD95ad33715ee615AAb8dAC6394E7b3F9',
      'SimulationRouter': '0x3C81eBE9892431B5c9B8Eff7904c2a09397014D1',
      'SubaccountRouter': '0x63e3fFcF0bBc43F2ed253134EBA534E31A268509',
      'GelatoRelayRouter': '0xE6c871230F758F03b39D4Fb5ea3fc7B49E9dAc64',
      'SubaccountGelatoRelayRouter': '0xC3969579D6ec54879F078c36F6B364cDbd1B557B',
      'GelatoRelayOrderChangeRouter': '0x6a9401b954913CBe9447fA0896C8307Ff743eb18',
      'SubaccountGelatoRelayOrderChangeRouter': '0x69D88133Dcb3BC949e29F844cB02b6419625D824',
      'OrderVault': '0x31eF83a530Fde1B38EE9A18093A333D8Bbbc40D5',
      'DepositVault': '0xF89e77e8Dc11691C9e8757e84aaFbCD8A67d7A55',
      'WithdrawalVault': '0x0628D46b5D145f183AdB6Ef1f2c97eD1C4701C55',
      'ShiftVault': '0xfe99609C4AA83ff6816b64563Bdffd7fa68753Ab',
      'GlvVault': '0x393053B58f9678C9c28c2cE941fF6cac49C3F8f9',
      'ChainlinkPriceFeedProvider': '0x90218fbb064b1475E4382b041Cc7ccF08AF718B0',
    },
  ),
  'avalanche': Deployment(
    chain_id=43114,
    api_url='https://avalanche.gmxapi.io',
    oracle_url='https://avalanche-api.gmxinfra.io',
    indexer_url=INDEXER_URL,
    priority_fee=150,  # what its nodes suggest
    contracts={
      'DataStore': '0x2F0b22339414ADeD7D5F06f9D604c7fF5b2fe3f6',
      'ReferralStorage': '0x827ED045002eCdAbEb6e2b0d1604cf5fC3d322F8',
      'Reader': '0x9390285097B4a1997B91F61AF756DCD2509FcD0F',
      'GlvReader': '0x79B6Bf52D49d215724951c5a9A541f8A2Ee165Bc',
      'Router': '0x820F5FfC5b525cD4d88Cd91aCf2c28F16530Cc68',
      'ExchangeRouter': '0x5b7693839ef8d767168891797B9d2f319e351672',
      'OrderChangeRouter': '0x89edC4e8e14466Ead5BdF4Eee227eeeF1C11C9d5',
      'GlvRouter': '0x5B8c1B498CCDDCAad36B5C81e48D773Ad338145D',
      'SimulationRouter': '0x25B13cEE3D0d3bB318C64d121b7c9983D0EBD795',
      'SubaccountRouter': '0x2A929c97Ec71ced74675C2b5175Afa8927A28404',
      'GelatoRelayRouter': '0xE9f7E49F7304D36Aae146B5Af7cE6f9421Dac2CF',
      'SubaccountGelatoRelayRouter': '0x4fe335118106542DeD0748Eebbf276dD92F386e3',
      'GelatoRelayOrderChangeRouter': '0xf2908C889d251D57942e87a5263E4feD18bbC31D',
      'SubaccountGelatoRelayOrderChangeRouter': '0xF191C2bB2792AFC98A1f9E499DA96763feE1e7C2',
      'OrderVault': '0xD3D60D22d415aD43b7e64b510D86A30f19B1B12C',
      'DepositVault': '0x90c670825d0C62ede1c5ee9571d6d9a17A722DFF',
      'WithdrawalVault': '0xf5F30B10141E1F63FC11eD772931A8294a591996',
      'ShiftVault': '0x7fC46CCb386e9bbBFB49A2639002734C3Ec52b39',
      'GlvVault': '0x527FB0bCfF63C47761039bB386cFE181A92a4701',
      'ChainlinkPriceFeedProvider': '0x86E284921273E1442f32ebd1b567Ce988Cf50dfE',
    },
  ),
  'megaeth': Deployment(
    chain_id=4326,
    api_url='https://megaeth.gmxapi.io',
    oracle_url='https://megaeth-api.gmxinfra.io',
    indexer_url=INDEXER_URL,
    contracts={
      'DataStore': '0xE43C7B694f6b652a9F4A0f275C008d18758Dce35',
      'ReferralStorage': '0xAd917849372eaEF498E982F90bA6459a43ecbd31',
      'Reader': '0x12c4E1A499f2fFcB55683F682549049e29d70Cba',
      'GlvReader': '0xE08885EA7860f19e5fb2AECbA892e8A6BA505C86',
      'Router': '0x1eAfB14236C489C28845EC04F78DECA5Fb9879Aa',
      'ExchangeRouter': '0x048Ee03a103d5caA06704634139495Da08E62Fd8',
      'GlvRouter': '0xF4706575f9241a07Af27E357Cac5149eac0A0AC7',
      'SimulationRouter': '0x79B6Bf52D49d215724951c5a9A541f8A2Ee165Bc',
      'SubaccountRouter': '0xe6550Bc32d08e28F9b20bFB1944551E538D7De4c',
      'GelatoRelayRouter': '0xd34f5ce2a26c6B67892ef633877e381Aba4f66c5',
      'SubaccountGelatoRelayRouter': '0x5B8c1B498CCDDCAad36B5C81e48D773Ad338145D',
      'OrderVault': '0xD5AE04762E2afb1506695b3F36286EBE7B0E6772',
      'DepositVault': '0x8231A60862F9b0bA93fFA050c0E94AC902D901d2',
      'WithdrawalVault': '0x0Ec53dda9676219dE63eC703212219b07811F33C',
      'ShiftVault': '0xC255c70b50623054CADbAD9A02E1CFE73d286666',
      'GlvVault': '0x52e4875EB5603d21912d30A1dBA6B0B97192459A',
      'ChainlinkPriceFeedProvider': '0xaD3051cB1aE3a86b335f12A9a41BD4d995a137ea',
    },
  ),
  'arbitrum-sepolia': Deployment(
    chain_id=421614,
    api_url='https://arbitrum-sepolia-test.gmxapi.ai',
    oracle_url='https://dolphin-app-a2dup.ondigitalocean.app',
    indexer_url=TESTNET_INDEXER_URL,
    stream_url='wss://arbitrum-sepolia-test.gmxapi.ai/v1/stream',
    contracts={
      'DataStore': '0xCF4c2C4c53157BcC01A596e3788fFF69cBBCD201',
      'ReferralStorage': '0xBbCdA58c228Bb29B5769778181c81Ac8aC546c11',
      'Reader': '0x1543f5e73b9d329d7DE25ADC98120F13D29bC53b',
      'GlvReader': '0xdC1d1039Dc78B82Ef5e3F6F7461a30b21082FD93',
      'Router': '0x72F13a44C8ba16a678CAD549F17bc9e06d2B8bD2',
      'ExchangeRouter': '0x3Fb6d5429612588510341eA60AacC282dB264295',
      'OrderChangeRouter': '0xD6DA84844c07FCCEf9bF5a7C55290DCD3E02Aa5d',
      'GlvRouter': '0x15bCdc0F55083D359dDACe542F807Ba93ba4661B',
      'SimulationRouter': '0x94dF25454a27237b51b72E91A41076a40b4bF3dE',
      'SubaccountRouter': '0xb72922b646d617515ED68A30a63Fe88B51277858',
      'GelatoRelayRouter': '0x0384909F08B93EB7B8Bf7c1a0b0B1c2F50233aea',
      'SubaccountGelatoRelayRouter': '0x842826C68d52Cd54b2C2Dee539C84d5249e02CA0',
      'GelatoRelayOrderChangeRouter': '0x0848d9af1d225246289d2e2D01E4e6ecCDe54b89',
      'SubaccountGelatoRelayOrderChangeRouter': '0xE5F37d9F651DCaA44C5a8443380e8c99a3B44A93',
      'OrderVault': '0x1b8AC606de71686fd2a1AEDEcb6E0EFba28909a2',
      'DepositVault': '0x809Ea82C394beB993c2b6B0d73b8FD07ab92DE5A',
      'WithdrawalVault': '0x7601c9dBbDCf1f5ED1E7Adba4EFd9f2cADa037A5',
      'ShiftVault': '0x6b6F9B7B9a6b69942DAE74FB95E694ec277117af',
      'GlvVault': '0x40bD50de0977c68ecB958ED4A065E14E1091ce64',
      'ChainlinkPriceFeedProvider': '0x7780E11552D5d070f971C5683466F9eB110afF32',
    },
  ),
}
"""Hosts and addresses as GMX's docs give them. The docs leave out the referral storage
everywhere, MegaETH's price feed provider, and the testnet's hosts, price feed provider and
relay and order change routers: those are the official SDK's.

References:
  - [Contract addresses](https://docs.gmx.io/docs/api/contracts/addresses/)
"""


def deployment_of(chain: Chain) -> Deployment:
  """The deployment `chain` names.

  Raises:
    ValueError: `chain` is not a known deployment.
  """
  deployment = DEPLOYMENTS.get(chain)
  if deployment is None:
    raise ValueError(
      f'Unknown chain {chain!r}: one of {", ".join(map(repr, DEPLOYMENTS))}'
    )
  return deployment
