"""
Pin the shared TLS context: every `wss://` connect reuses one `ssl.SSLContext` instead of
`websockets` building (and loading the trust store into) a new one per connect.
"""
from dataclasses import dataclass
from http import HTTPStatus
import ssl

import pytest
import websockets
from websockets.asyncio.server import ServerConnection, serve
from websockets.http11 import Request, Response

from typed_core.exceptions import NetworkError
from typed_core.ws import Socket

class Opened(Exception):
  """Raised by the fake `connect` to stop right after recording its arguments."""

@dataclass
class QuietSocket(Socket):
  """`Socket` that ignores messages."""

  def on_msg(self, msg: str | bytes):
    """Ignore the message."""

def record(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
  """Replace `websockets.connect` with a fake that records its keyword arguments."""
  calls: list[dict] = []
  async def connect(url: str, **kwargs):
    """Record the call and fail before any network access."""
    calls.append(kwargs)
    raise Opened
  monkeypatch.setattr(websockets, 'connect', connect)
  return calls

@pytest.mark.asyncio
async def test_wss_connects_share_one_context(monkeypatch: pytest.MonkeyPatch):
  """Two sockets, two connects each: one `SSLContext` object for all four."""
  calls = record(monkeypatch)
  for url in ('wss://a.example', 'WSS://b.example'):
    socket = QuietSocket(url)
    for _ in range(2):
      with pytest.raises(Opened):
        await socket.force_open()
  contexts = [call['ssl'] for call in calls]
  assert len(contexts) == 4
  assert isinstance(contexts[0], ssl.SSLContext)
  assert all(context is contexts[0] for context in contexts)

@pytest.mark.asyncio
async def test_ws_connect_passes_no_context(monkeypatch: pytest.MonkeyPatch):
  """A plain `ws://` URL gets no `ssl` argument, so websockets picks TLS per URI itself."""
  calls = record(monkeypatch)
  with pytest.raises(Opened):
    await QuietSocket('ws://localhost:1').force_open()
  assert 'ssl' not in calls[0]

@pytest.mark.asyncio
async def test_ws_redirect_to_wss_is_a_network_error():
  """A `ws://` server redirecting to `wss://` still fails as a `NetworkError`.

  An explicit `ssl=None` would survive the redirect and make websockets raise
  `ValueError('ssl=None is incompatible with a wss:// URI')` instead.
  """
  def redirect(connection: ServerConnection, request: Request) -> Response:
    """Send every handshake to a `wss://` address where nothing listens."""
    response = connection.respond(HTTPStatus.MOVED_PERMANENTLY, '')
    response.headers['Location'] = 'wss://127.0.0.1:1/'
    return response
  async def handler(connection: ServerConnection):
    """Never reached: every handshake is redirected."""
  async with serve(handler, '127.0.0.1', 0, process_request=redirect) as server:
    port = server.sockets[0].getsockname()[1]
    with pytest.raises(NetworkError):
      await QuietSocket(f'ws://127.0.0.1:{port}/').force_open()
