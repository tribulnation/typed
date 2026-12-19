"""EIP-712 and SIWE signatures, checked against vectors produced by the official
`@evedex/exchange-crypto` 1.1.6 (ethers v6) and `siwe` 3 with one throwaway, never-funded key.

The inputs are the SDK's unnormalized ones (`0.0012345678912`), so these also pin the
8-decimal rounding: half-up for orders, down for withdrawals.
"""

from datetime import datetime, timezone

from eth_account import Account
from eth_account.messages import encode_defunct
import pytest

from typed_evedex.core.auth import siwe_message
from typed_evedex.core.exc import ApiError, LogicError
from typed_evedex.core.signing import expire_at, order_id, sign_action, sign_typed

KEY = '0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcaf784d7bf4f2ff80'  # gitleaks:allow -- offline signature-vector fixture
ACCOUNT = Account.from_key(KEY)
DEMO = 421614
PROD = 42161

CASES = [
  (
    'new_limit_order',
    421614,
    {
      'id': '00483:0123456789abcdef0123456789',
      'instrument': 'BTCUSD:DEMO',
      'side': 'BUY',
      'leverage': 2,
      'quantity': '0.0012345678912',
      'limitPrice': '50000.123456785',
      'postOnly': 'yes',
    },
    {
      'id': '00483:0123456789abcdef0123456789',
      'instrument': 'BTCUSD:DEMO',
      'side': 'BUY',
      'leverage': 2,
      'quantity': '0.00123457',
      'limitPrice': '50000.12345679',
      'chainId': '421614',
      'postOnly': 'yes',
      'signature': '0x87056d50aa0c727e3e1ead2ce3751b71d902881085e857b10e2d74b1d493254f4f88ba3cc89e10f6c0b0fb8afc229b93420bb65b45a62e950d3996d1b06dcb701b',
    },
  ),
  (
    'new_market_order',
    42161,
    {
      'id': '00483:aaaaaaaaaaaaaaaaaaaaaaaaaa',
      'instrument': 'ETHUSD',
      'side': 'SELL',
      'timeInForce': 'IOC',
      'leverage': 5,
      'cashQuantity': '25.5',
    },
    {
      'id': '00483:aaaaaaaaaaaaaaaaaaaaaaaaaa',
      'instrument': 'ETHUSD',
      'side': 'SELL',
      'timeInForce': 'IOC',
      'leverage': 5,
      'cashQuantity': '25.5',
      'chainId': '42161',
      'signature': '0x1642880286eee5f59ef74e9e3b75488ddb6e11cccc31b17c899b4fbe564b9a087697038500870c1fed15862c8364a5edbfe053447797e24ece9466126c508a9e1c',
    },
  ),
  (
    'new_stop_limit_order',
    421614,
    {
      'id': '00483:bbbbbbbbbbbbbbbbbbbbbbbbbb',
      'instrument': 'BTCUSD:DEMO',
      'side': 'SELL',
      'leverage': 1,
      'quantity': '0.001',
      'limitPrice': '60000',
      'stopPrice': '60100.5',
    },
    {
      'id': '00483:bbbbbbbbbbbbbbbbbbbbbbbbbb',
      'instrument': 'BTCUSD:DEMO',
      'side': 'SELL',
      'leverage': 1,
      'quantity': '0.001',
      'limitPrice': '60000',
      'stopPrice': '60100.5',
      'chainId': '421614',
      'signature': '0x2f1c5fd25f7a80fbd879d89d6f39882501404a52fdab22898066a2722f4a8936375e78753ee31a031f9ca7731504ff14c9c4576443d00cb54467a8b1896ee7421b',
    },
  ),
  (
    'position_close_order',
    421614,
    {
      'id': '00483:cccccccccccccccccccccccccc',
      'instrument': 'BTCUSD:DEMO',
      'leverage': 1,
      'quantity': '0.002',
    },
    {
      'id': '00483:cccccccccccccccccccccccccc',
      'instrument': 'BTCUSD:DEMO',
      'leverage': 1,
      'quantity': '0.002',
      'chainId': '421614',
      'signature': '0x45fd6362d09231ce767200a895a87f2be3a794fd8b6d785be11438433721315e4bdf462171f747d738baca9f87cd77de0c09c15e665795c9e8cebb15292c85741b',
    },
  ),
  (
    'replace_limit_order',
    421614,
    {
      'orderId': '00483:dddddddddddddddddddddddddd',
      'quantity': '0.003',
      'limitPrice': '49999.99',
    },
    {
      'orderId': '00483:dddddddddddddddddddddddddd',
      'quantity': '0.003',
      'limitPrice': '49999.99',
      'signature': '0x9d23b41c04fe19942a34bcf78407f3b9e94322312fbe4bf7591c6676a38c67784d3d59bd0e81ba4211964c5464a22c46823391fd5da143811bedac98b7800ec71c',
    },
  ),
  (
    'new_take_profit_stop_loss',
    421614,
    {
      'instrument': 'BTCUSD:DEMO',
      'type': 'take-profit',
      'side': 'SELL',
      'quantity': '0.001',
      'price': '70000',
    },
    {
      'instrument': 'BTCUSD:DEMO',
      'type': 'take-profit',
      'side': 'SELL',
      'quantity': '0.001',
      'price': '70000',
      'signature': '0xa6f8978e725b0e7a1097151f8f19221ee9086a65fb023e471e95a013aaadb41941d1100bf61d56ea4c7acfd7145de5eb89b027b8daac736a409eb008388d174c1b',
    },
  ),
  (
    'withdraw',
    421614,
    {
      'recipient': '0x500d75F1329cf98352c32Cf238c2192ca78faFFE',
      'amount': '12.345678919',
    },
    {
      'recipient': '0x500d75F1329cf98352c32Cf238c2192ca78faFFE',
      'amount': '12.34567891',
      'signature': '0x9d2a180c3f4af5400bf88e25f358fdd922a29d2e40c55bc9c25a573ad0c168192893d3d669f49da0f961318279f64b14783cc74195032bc1a80adce67b3346041c',
    },
  ),
]


@pytest.mark.parametrize(('action', 'chain_id', 'body', 'expected'), CASES)
def test_sign_action(action, chain_id, body, expected):
  """`sign_action` reproduces the SDK's normalized body and signature."""
  assert sign_action(ACCOUNT, action, body, chain_id=chain_id) == expected


def test_create_api_key():
  """`create_new_api_key` signs `scopes` comma-joined."""
  body = sign_action(
    ACCOUNT,
    'create_new_api_key',
    {'expireAt': 1800000000, 'scopes': ['exchange']},
    chain_id=DEMO,
  )
  assert (
    body['signature']
    == '0xd2007b939171f6f0c688df47477767f2da6ca0f2b4d0df1ba871b506b48fd82e55d42352fae220f46d833ebea4a4052768e18e454dc6541937703ccc9a3e28021c'
  )
  assert (
    sign_typed(
      ACCOUNT,
      'create_new_api_key',
      {'expireAt': 1800000000, 'scopes': 'exchange'},
      chain_id=DEMO,
    )
    == '0xd2007b939171f6f0c688df47477767f2da6ca0f2b4d0df1ba871b506b48fd82e55d42352fae220f46d833ebea4a4052768e18e454dc6541937703ccc9a3e28021c'
  )


def test_siwe_message():
  """The SIWE message and its `personal_sign` signature match the `siwe` package."""
  message = siwe_message(
    address=ACCOUNT.address.lower(),
    chain_id=DEMO,
    nonce='g3LFutfvWJMaOWdbF',
    issued_at=datetime(2026, 11, 19, 11, 20, 51, 255000, tzinfo=timezone.utc),
  )
  assert (
    message
    == 'https://evedex.com wants you to sign in with your Ethereum account:\n0x500d75F1329cf98352c32Cf238c2192ca78faFFE\n\nSign in to evedex.com\n\nURI: https://evedex.com\nVersion: 1\nChain ID: 421614\nNonce: g3LFutfvWJMaOWdbF\nIssued At: 2026-11-19T11:20:51.255Z'
  )
  signature = ACCOUNT.sign_message(encode_defunct(text=message)).signature.hex()
  assert (
    '0x' + signature.removeprefix('0x')
    == '0xe3fb0477b72cea2cea0f6d5982c895d7443aee9e466cad2ff54f5ee579ac6c8645c091c42e0cde2e9893bdae7a3238c37a9a7fe7a1d852299d3a7019ff3ddae01c'
  )


def test_order_id():
  """Order ids carry the day count since 2025-07-24 and 26 hex characters."""
  oid = order_id(datetime(2026, 11, 19, 12, tzinfo=timezone.utc))
  day, rest = oid.split(':')
  assert day == '00483'
  assert len(rest) == 26
  int(rest, 16)


def test_generated_id():
  """An order create without an `id` gets one."""
  body = sign_action(
    ACCOUNT,
    'new_limit_order',
    {
      'instrument': 'BTCUSD:DEMO',
      'side': 'BUY',
      'leverage': 1,
      'quantity': '1',
      'limitPrice': '1',
    },
    chain_id=DEMO,
  )
  assert len(body['id']) == 32


@pytest.mark.parametrize(
  'body',
  [
    {'instrument': 'BTCUSD:DEMO', 'side': 'BUY', 'leverage': 1, 'quantity': '1'},
    {
      'instrument': 'BTCUSD:DEMO',
      'side': 'BUY',
      'leverage': 1,
      'quantity': '-1',
      'limitPrice': '1',
    },
    {
      'instrument': 'BTCUSD:DEMO',
      'side': 'BUY',
      'leverage': 1,
      'quantity': 'abc',
      'limitPrice': '1',
    },
  ],
  ids=['missing-field', 'negative', 'not-a-number'],
)
def test_invalid_input_is_logic_error(body):
  """Invalid caller input is refused before signing as a `LogicError`, never an
  `ApiError`: nothing reached the venue."""
  with pytest.raises(LogicError) as info:
    sign_action(ACCOUNT, 'new_limit_order', body, chain_id=DEMO)
  assert not isinstance(info.value, ApiError)


def test_invalid_expire_at_is_logic_error():
  """An unparseable API-key expiry is a `LogicError`."""
  with pytest.raises(LogicError):
    expire_at('not a date')


def test_leverage_uint32_official_vector():
  """Official crypto 1.1.6 uses uint32, including leverage above uint8's range.

  Generated with ethers Wallet.signTypedData and the published package's
  EIP712Schemas.createLimitOrder and getDomainData, using the fixed offline signature-vector key.
  """
  signed = sign_action(
    ACCOUNT,
    'new_limit_order',
    {
      'id': '00483:eeeeeeeeeeeeeeeeeeeeeeeeee',
      'instrument': 'BTCUSD:DEMO',
      'side': 'BUY',
      'leverage': 300,
      'quantity': '0.001',
      'limitPrice': '50000',
    },
    chain_id=DEMO,
  )
  assert (
    signed['signature']
    == '0x1e379b82c7a5baf7d9d8bc92d11e2f712a160b468b1c6613d58fd45fc1d2a4fe036f277bf8d3d44d3bd645c979c4600e2225034bd13c0c1bcbd68e907f0b29b11c'
  )
