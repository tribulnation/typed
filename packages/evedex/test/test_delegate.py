"""Delegate mode isolates trading signatures from owner authentication."""

from contextlib import asynccontextmanager
import json

from eth_account import Account
import httpx
import pytest
from typed_core.http import HttpClient

from typed_evedex import Evedex
from typed_evedex.core.exc import AuthError
from typed_evedex.core.signing import sign_action

KEY = '0x' + bytes(range(1, 33)).hex()
"""Deterministic public test bytes, never a service credential."""

OWNER = '0x0000000000000000000000000000000000000001'
DELEGATE = Account.from_key(KEY).address


@asynccontextmanager
async def delegated(*, wallet=OWNER, registered=True):
  """Capture every request; no external service or account is used."""
  requests = []

  def handle(request):
    requests.append(request)
    if request.url.path == '/api/user/me':
      return httpx.Response(200, json={'wallet': wallet})
    if request.url.path == '/api/user/oct/delegate':
      return httpx.Response(
        200, json={'list': [{'delegate': DELEGATE}] if registered else []}
      )
    return httpx.Response(200, json={})

  http = HttpClient()
  http._client = httpx.AsyncClient(transport=httpx.MockTransport(handle))
  root = Evedex.new(
    env='demo',
    delegate_private_key=KEY,
    owner_address=OWNER,
    api_key='TEST_API_KEY',
    http=http,
    validate=False,
  )
  try:
    yield root, requests
  finally:
    await http.__aexit__(None, None, None)


@pytest.mark.asyncio
async def test_delegate_signs_without_owner_login(monkeypatch):
  """A tempting owner environment is ignored; the API identity is checked once."""
  monkeypatch.setenv('EVEDEX_DEMO_PRIVATE_KEY', 'invalid-owner-key-must-not-be-read')
  monkeypatch.setenv('EVEDEX_DEMO_ADDRESS', 'invalid-owner-address-must-not-be-read')
  async with delegated() as (root, requests):
    assert root.exchange_client.session is None
    assert root.auth_client.session is None
    assert root.streams_client.conn.session is None
    body = dict(
      instrument='BTCUSD:DEMO',
      side='BUY',
      leverage=1,
      quantity='0.001',
      limit_price='50000',
    )
    await root.exchange.orders.place_limit(**body)
    await root.exchange.orders.cancel('00507:aaaaaaaaaaaaaaaaaaaaaaaaaa')
    assert [r.url.path for r in requests] == [
      '/api/user/me',
      '/api/user/oct/delegate',
      '/api/v2/order/limit',
      '/api/order/00507:aaaaaaaaaaaaaaaaaaaaaaaaaa',
    ]
    assert all(r.headers['X-API-Key'] == 'TEST_API_KEY' for r in requests)
    assert all('Authorization' not in r.headers for r in requests)
    wire = json.loads(requests[2].content)
    expected = sign_action(
      Account.from_key(KEY), 'new_limit_order', wire, chain_id=421614
    )
    assert wire['signature'] == expected['signature']
    assert KEY not in repr(root.credentials)
    assert 'TEST_API_KEY' not in repr(root.credentials)


@pytest.mark.asyncio
@pytest.mark.parametrize(
  ('wallet', 'registered', 'message'),
  [
    ('0x0000000000000000000000000000000000000002', True, 'identity mismatch'),
    (OWNER, False, 'not authorized'),
    ('bad-address', True, 'no valid wallet'),
  ],
)
async def test_bad_identity_never_trades(wallet, registered, message):
  """Mismatch or missing delegation fails before a write, even without entering root."""
  async with delegated(wallet=wallet, registered=registered) as (root, requests):
    with pytest.raises(AuthError, match=message):
      await root.exchange.orders.cancel('00507:aaaaaaaaaaaaaaaaaaaaaaaaaa')
    assert all(r.method == 'GET' for r in requests)


@pytest.mark.asyncio
async def test_owner_only_calls_fail_before_network():
  """Signing, presigned sends, auth and unrelated writes all require owner mode."""
  async with delegated() as (root, requests):
    for action, body in [
      ('withdraw', {'recipient': OWNER, 'amount': '1'}),
      ('create_new_api_key', {'expireAt': None, 'scopes': ['exchange']}),
      ('oauth_consent', {'oauthRequestId': 'example'}),
    ]:
      with pytest.raises(AuthError, match='owner mode'):
        root.exchange_client.sign(action, body)
    with pytest.raises(AuthError, match='owner mode'):
      root.exchange.transfers.sign_withdraw(OWNER, amount='1')
    for method, path in [
      ('POST', '/api/transfer/pf/withdraw'),
      ('POST', '/api/user/account'),
      ('POST', '/api/cashback/withdraw'),
    ]:
      with pytest.raises(AuthError, match='owner mode'):
        await root.exchange_client.request(method, path, auth='private', content='{}')
    with pytest.raises(AuthError, match='owner mode'):
      await root.auth.api_keys.list()
    with pytest.raises(AuthError, match='owner mode'):
      await root.auth_client.request(
        'POST', '/auth/user/sign-up', auth='public', json={}
      )
    assert requests == []


@pytest.mark.asyncio
async def test_delegate_private_stream_refused_before_connect():
  """No delegate SIWE or lossy polling substitute is hidden behind a private stream."""
  async with delegated() as (root, requests):
    with pytest.raises(AuthError, match='delegate mode has no private stream'):
      async with root.streams.account.fills():
        pytest.fail('A private stream must not open')
    assert requests == []


@pytest.mark.parametrize(
  'kwargs',
  [
    {'delegate_private_key': KEY},
    {'owner_address': OWNER},
    {'delegate_private_key': '', 'owner_address': OWNER, 'api_key': 'test'},
    {
      'delegate_private_key': KEY,
      'owner_address': OWNER,
      'api_key': 'test',
      'private_key': KEY,
    },
    {
      'delegate_private_key': KEY,
      'owner_address': OWNER,
      'api_key': 'test',
      'address': OWNER,
    },
    {
      'delegate_private_key': KEY,
      'owner_address': OWNER,
      'api_key': 'test',
      'public': True,
    },
    {'delegate_private_key': KEY, 'owner_address': DELEGATE, 'api_key': 'test'},
  ],
)
def test_partial_or_mixed_delegate_config_refused(kwargs, monkeypatch):
  """Partial delegate configuration must never activate owner-key fallback."""
  monkeypatch.setenv('EVEDEX_DEMO_PRIVATE_KEY', KEY)
  monkeypatch.setenv('EVEDEX_DEMO_API_KEY', 'not-an-explicit-api-key')
  with pytest.raises(AuthError):
    Evedex.new(env='demo', **kwargs)


@pytest.mark.asyncio
async def test_failed_identity_enter_closes_http_pool(monkeypatch):
  """An identity failure during context entry releases the HTTP client it opened."""

  async def enter(pool):
    return pool

  monkeypatch.setattr(HttpClient, '__aenter__', enter)
  async with delegated(wallet='invalid') as (root, requests):
    pool = root.http._client
    with pytest.raises(AuthError, match='no valid wallet'):
      await root.__aenter__()
    assert pool.is_closed
    assert [r.url.path for r in requests] == ['/api/user/me']


@pytest.mark.asyncio
@pytest.mark.parametrize('operation', ['replace', 'close', 'batch', 'leverage'])
async def test_delegate_order_management_uses_api_identity(operation):
  """Every order-management write validates identity without creating a login."""
  async with delegated() as (root, requests):
    if operation == 'replace':
      await root.exchange.orders.replace_limit(
        '00507:aaaaaaaaaaaaaaaaaaaaaaaaaa', quantity='0.001', limit_price='50000'
      )
      expected = '/api/order/00507:aaaaaaaaaaaaaaaaaaaaaaaaaa/limit'
    elif operation == 'close':
      await root.exchange.positions.close(
        instrument='BTCUSD:DEMO', quantity='0.001', leverage=1
      )
      expected = '/api/v2/position/BTCUSD:DEMO/close'
    elif operation == 'batch':
      await root.exchange.orders.replace_limit_batch(
        'BTCUSD:DEMO',
        orders=[
          {
            'orderId': '00507:aaaaaaaaaaaaaaaaaaaaaaaaaa',
            'quantity': '0.001',
            'limitPrice': '50000',
          }
        ],
      )
      expected = '/api/order/limit/BTCUSD:DEMO'
    else:
      await root.exchange.positions.set_leverage('BTCUSD:DEMO', leverage=2)
      expected = '/api/position/BTCUSD:DEMO'
    assert [r.url.path for r in requests[:2]] == [
      '/api/user/me',
      '/api/user/oct/delegate',
    ]
    assert requests[-1].url.path == expected
    assert requests[-1].headers['X-API-Key'] == 'TEST_API_KEY'
    assert root.exchange_client.session is None


@pytest.mark.asyncio
async def test_external_ownerless_session_never_gates_rest_or_unlocks_owner_calls():
  """A stream session without tokens neither blocks API-key trading nor signs as owner."""
  from typed_evedex.core.auth import Session
  from typed_evedex.core.environments import ENVIRONMENTS

  async with delegated() as (root, requests):
    session = Session(account=None, profile=ENVIRONMENTS['demo'], http=root.http)
    client = Evedex.new(
      env='demo',
      delegate_private_key=KEY,
      owner_address=OWNER,
      api_key='TEST_API_KEY',
      stream_session=session,
      validate=False,
    )
    assert client.streams_client.conn.session is session
    assert client.http is root.http
    await client.exchange.orders.place_limit(
      instrument='BTCUSD:DEMO',
      side='BUY',
      leverage=1,
      quantity='0.001',
      limit_price='50000',
    )
    await client.exchange.orders.replace_limit(
      '00507:aaaaaaaaaaaaaaaaaaaaaaaaaa', quantity='0.001', limit_price='50000'
    )
    await client.exchange.positions.close(
      instrument='BTCUSD:DEMO', quantity='0.001', leverage=1
    )
    await client.exchange.positions.set_leverage('BTCUSD:DEMO', leverage=2)
    await client.exchange.tpsl.create(
      'BTCUSD:DEMO',
      type='stop-loss',
      side='SELL',
      quantity='0',
      price='40000',
      order=None,
    )
    await client.exchange.orders.cancel('00507:aaaaaaaaaaaaaaaaaaaaaaaaaa')
    assert [(r.method, r.url.path) for r in requests] == [
      ('GET', '/api/user/me'),
      ('GET', '/api/user/oct/delegate'),
      ('POST', '/api/v2/order/limit'),
      ('PUT', '/api/order/00507:aaaaaaaaaaaaaaaaaaaaaaaaaa/limit'),
      ('POST', '/api/v2/position/BTCUSD:DEMO/close'),
      ('PUT', '/api/position/BTCUSD:DEMO'),
      ('POST', '/api/tpsl/BTCUSD:DEMO'),
      ('DELETE', '/api/order/00507:aaaaaaaaaaaaaaaaaaaaaaaaaa'),
    ]
    assert all(r.headers['X-API-Key'] == 'TEST_API_KEY' for r in requests)
    assert all('Authorization' not in r.headers for r in requests)
    assert session.tokens is None
    with pytest.raises(AuthError, match='owner mode'):
      client.exchange.transfers.sign_withdraw(OWNER, amount='1')


def test_external_session_cannot_supply_an_owner_key():
  """Explicit stream sessions reject signing keys and cross-environment sessions."""
  from typed_evedex.core.auth import Session
  from typed_evedex.core.environments import ENVIRONMENTS

  http = HttpClient()
  for session in [
    Session(account=Account.from_key(KEY), profile=ENVIRONMENTS['demo'], http=http),
    Session(account=None, profile=ENVIRONMENTS['prod'], http=http),
  ]:
    with pytest.raises(AuthError, match='External stream sessions'):
      Evedex.new(
        env='demo',
        delegate_private_key=KEY,
        owner_address=OWNER,
        api_key='TEST_API_KEY',
        stream_session=session,
      )


@pytest.mark.asyncio
@pytest.mark.parametrize(
  'wallet', [OWNER, '0x0000000000000000000000000000000000000002']
)
async def test_stream_session_is_tied_to_the_api_key_wallet(wallet):
  """Private channels are named only after the session's wallet matches owner_address."""
  from typed_evedex.core.auth import Session
  from typed_evedex.core.environments import ENVIRONMENTS

  def handle(request):
    assert request.headers['Authorization'] == 'Bearer FIXTURE_ACCESS'
    return httpx.Response(200, json={'wallet': wallet.lower(), 'exchangeId': 7})

  http = HttpClient()
  http._client = httpx.AsyncClient(transport=httpx.MockTransport(handle))
  session = Session(account=None, profile=ENVIRONMENTS['demo'], http=http)
  session.store(
    {'token': {'accessToken': 'FIXTURE_ACCESS', 'refreshToken': 'FIXTURE_REFRESH'}}
  )
  try:
    Evedex.new(
      env='demo',
      delegate_private_key=KEY,
      owner_address=OWNER,
      api_key='TEST_API_KEY',
      stream_session=session,
    )
    assert session.owner_wallet == OWNER
    if wallet == OWNER:
      assert await session.user_exchange_id() == 7
    else:
      with pytest.raises(AuthError, match='different exchange wallet'):
        await session.user_exchange_id()
      assert session.exchange_id is None
    with pytest.raises(AuthError, match='different owner wallet'):
      Evedex.new(
        env='demo',
        delegate_private_key=KEY,
        owner_address='0x0000000000000000000000000000000000000003',
        api_key='TEST_API_KEY',
        stream_session=session,
      )
  finally:
    await http.__aexit__(None, None, None)


@pytest.mark.asyncio
@pytest.mark.parametrize(
  'wallet', [OWNER, '0x0000000000000000000000000000000000000002']
)
async def test_stream_session_cached_exchange_id_is_rechecked(wallet):
  """An exchangeId cached before the session was tied to a wallet is checked again."""
  from typed_evedex.core.auth import Session
  from typed_evedex.core.environments import ENVIRONMENTS

  calls = []

  def handle(request):
    calls.append(request.url.path)
    return httpx.Response(200, json={'wallet': wallet.lower(), 'exchangeId': 7})

  http = HttpClient()
  http._client = httpx.AsyncClient(transport=httpx.MockTransport(handle))
  session = Session(account=None, profile=ENVIRONMENTS['demo'], http=http)
  session.store(
    {'token': {'accessToken': 'FIXTURE_ACCESS', 'refreshToken': 'FIXTURE_REFRESH'}}
  )
  try:
    assert await session.user_exchange_id() == 7
    assert len(calls) == 1
    Evedex.new(
      env='demo',
      delegate_private_key=KEY,
      owner_address=OWNER,
      api_key='TEST_API_KEY',
      stream_session=session,
    )
    if wallet == OWNER:
      assert await session.user_exchange_id() == 7
      assert len(calls) == 1  # the wallet cached with the id already matches
    else:
      with pytest.raises(AuthError, match='different exchange wallet'):
        await session.user_exchange_id()
      assert session.exchange_id is None
  finally:
    await http.__aexit__(None, None, None)


@pytest.mark.asyncio
async def test_private_subscribe_refreshes_expired_token_once(monkeypatch):
  """An expired subscribe is retried once with a renewed JWT, never a delegate login."""
  from types import SimpleNamespace
  from unittest.mock import AsyncMock
  from typed_evedex.core.transport.ws import CentrifugoConnection

  async with delegated() as (root, requests):
    connection = root.streams_client.conn
    connection.session = SimpleNamespace(
      access_token=AsyncMock(return_value='FIXTURE_OLD'),
      rejected=AsyncMock(return_value='FIXTURE_NEW'),
    )
    commands = []

    async def rpc(conn, command):
      """Expire the first subscription and accept the replacement."""
      commands.append(command['subscribe']['data']['accessToken'])
      return (
        {'error': {'code': 109, 'message': 'expired'}}
        if len(commands) == 1
        else {'subscribe': {}}
      )

    monkeypatch.setattr(CentrifugoConnection, 'rpc_request', rpc)
    await connection.request_subscription('fixture:private', {'private': True})
    assert commands == ['FIXTURE_OLD', 'FIXTURE_NEW']
    connection.session.rejected.assert_awaited_once_with('FIXTURE_OLD')
    assert requests == []
