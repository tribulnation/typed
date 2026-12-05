"""`NetworkError.sent` tells a request that never left from one that may have executed."""

import pickle
import traceback
from unittest.mock import AsyncMock

import httpx
import pytest

from typed_core.exceptions import NetworkError
from typed_core.http import HttpClient

CASES: list[tuple[type[httpx.HTTPError], bool | None]] = [
  (httpx.ConnectError, False),
  (httpx.ConnectTimeout, False),
  (httpx.PoolTimeout, False),
  (httpx.ProxyError, False),
  (httpx.UnsupportedProtocol, False),
  (httpx.ReadTimeout, True),
  (httpx.ReadError, True),
  (httpx.DecodingError, True),
  (httpx.TooManyRedirects, True),
  (httpx.WriteTimeout, None),
  (httpx.WriteError, None),
  (httpx.RemoteProtocolError, None),
  (httpx.LocalProtocolError, None),
  (httpx.CloseError, None),
]


@pytest.mark.parametrize('error_type, sent', CASES, ids=[case[0].__name__ for case in CASES])
@pytest.mark.asyncio
async def test_sent_follows_the_transport_error(
  monkeypatch: pytest.MonkeyPatch, error_type: type[httpx.HTTPError], sent: bool | None,
):
  """`sent` is set from the HTTPX error class, which stays available as the cause."""
  url = 'https://example.invalid/api/withdraw?signature=secret'
  monkeypatch.setattr(httpx.AsyncClient, 'request', AsyncMock(side_effect=error_type(f'boom {url}')))

  async with HttpClient() as client:
    with pytest.raises(NetworkError) as caught:
      await client.request('POST', url)

  assert caught.value.sent is sent
  assert type(caught.value.__cause__) is error_type
  rendered = ''.join(traceback.format_exception(caught.value))
  assert 'secret' not in rendered
  assert error_type.__name__ in rendered


def test_sent_defaults_to_unknown_and_survives_pickling():
  """A `NetworkError` raised elsewhere (WebSocket, gRPC) does not claim to know."""
  assert NetworkError('closed').sent is None
  error = pickle.loads(pickle.dumps(NetworkError('refused', sent=False)))
  assert error.sent is False
  assert error.args == ('refused',)
