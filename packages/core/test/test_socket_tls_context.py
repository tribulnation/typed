"""
Pin the shared TLS context: every `wss://` connect reuses one `ssl.SSLContext` instead of
`websockets` building (and loading the trust store into) a new one per connect.
"""
from dataclasses import dataclass
import ssl

import pytest

from typed_core.ws import Socket
from typed_core.ws import socket as socket_module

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
  monkeypatch.setattr(socket_module.websockets, 'connect', connect)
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
  """A plain `ws://` URL gets `ssl=None`, which `websockets` requires for it."""
  calls = record(monkeypatch)
  with pytest.raises(Opened):
    await QuietSocket('ws://localhost:1').force_open()
  assert calls[0]['ssl'] is None
