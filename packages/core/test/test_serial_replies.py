"""Replies without an identifier stay paired with their requests."""

from dataclasses import dataclass, field
from datetime import timedelta
import asyncio
import json

import pytest
import pytest_asyncio
from websockets.asyncio.server import ServerConnection, serve

from typed_core.exceptions import NetworkError
from typed_core.ws import SerialReplies, Streams

pytestmark = pytest.mark.asyncio

TIMEOUT = 5


@dataclass
class Client(SerialReplies, Streams):
  """Subscribes over a connection whose replies only echo the channel."""

  flushed: asyncio.Event | None = None
  """What `send` waits for once the message is out, like a full write buffer."""

  async def send(self, msg: object):
    ws = await self.ws
    await ws.send(json.dumps(msg))
    if self.flushed is not None:
      await self.flushed.wait()

  def parse_msg(self, msg: str | bytes):
    self.replies.put_nowait(json.loads(msg))

  async def request_subscription(self, channel, params=None):
    return await self.request(channel)

  async def request_unsubscription(self, channel, params=None):
    return await self.request(channel)


@dataclass
class Venue:
  """Echoes each request once `release` is set, except these: `lost` gets no reply, `mute`
  stops the server from reading, `drop` drops the connection, and `last` does so in the
  same write as its reply."""

  release: asyncio.Event = field(default_factory=asyncio.Event)
  received: asyncio.Queue = field(default_factory=asyncio.Queue)

  async def handle(self, conn: ServerConnection):
    async for msg in conn:
      self.received.put_nowait(msg)
      if json.loads(msg) == 'drop':
        return
      if json.loads(msg) == 'mute':
        conn.transport.pause_reading()
        continue
      await self.release.wait()
      if json.loads(msg) == 'last':
        conn.protocol.send_text(str(msg).encode())
        conn.protocol.send_close(1000)
        conn.transport.write(b''.join(conn.protocol.data_to_send()))
        conn.transport.close()
        return
      if json.loads(msg) != 'lost':
        await conn.send(msg)


@pytest_asyncio.fixture
async def venue():
  yield Venue()


@pytest_asyncio.fixture
async def client(venue: Venue):
  async with serve(venue.handle, '127.0.0.1', 0, close_timeout=0.1) as server:
    port = next(iter(server.sockets)).getsockname()[1]
    async with Client(f'ws://127.0.0.1:{port}') as client:
      yield client


async def cancelled(client: Client, venue: Venue, channel: str):
  """Subscribe to `channel`, and cancel once the request has arrived."""
  task = asyncio.ensure_future(client.subscribe(channel).connect())
  await venue.received.get()
  task.cancel()
  with pytest.raises(asyncio.CancelledError):
    await task


async def reply(client: Client, channel: str):
  """Subscribe to `channel` and return the reply."""
  return (await asyncio.wait_for(client.subscribe(channel).connect(), TIMEOUT)).reply


async def test_cancelled_requests_do_not_shift_the_replies(client: Client, venue: Venue):
  await cancelled(client, venue, 'a')
  waiting = asyncio.ensure_future(reply(client, 'b'))
  await asyncio.sleep(0)
  venue.release.set()
  assert await waiting == 'b'
  assert await reply(client, 'c') == 'c'


async def test_two_cancelled_requests(client: Client, venue: Venue):
  venue.release.set()
  for channel in ('a', 'b'):
    await cancelled(client, venue, channel)
  assert await reply(client, 'c') == 'c'


async def test_a_new_connection_expects_no_old_replies(client: Client, venue: Venue):
  await cancelled(client, venue, 'a')
  venue.release.set()
  with pytest.raises(NetworkError):
    await reply(client, 'drop')
  assert await reply(client, 'b') == 'b'


async def test_cancelled_while_sending(client: Client, venue: Venue):
  client.flushed = asyncio.Event()
  await cancelled(client, venue, 'a')
  client.flushed = None
  venue.release.set()
  assert await reply(client, 'b') == 'b'


async def test_a_message_that_cannot_be_sent(client: Client, venue: Venue):
  venue.release.set()
  await reply(client, 'a')
  with pytest.raises(TypeError):
    await client.request(object())
  assert await reply(client, 'b') == 'b'


async def test_a_drop_ends_the_request(client: Client):
  with pytest.raises(NetworkError):
    await asyncio.wait_for(client.request('drop'), TIMEOUT)


async def test_no_reply_closes_the_connection(client: Client, venue: Venue):
  client.timeout = timedelta(seconds=0.2)
  venue.release.set()
  ctx = await client.ctx
  with pytest.raises(NetworkError):
    await asyncio.wait_for(client.request('lost'), TIMEOUT)
  assert not ctx.alive
  assert await reply(client, 'b') == 'b'


async def test_a_cancelled_request_without_reply_costs_one_more(
  client: Client, venue: Venue
):
  client.timeout = timedelta(seconds=0.2)
  venue.release.set()
  await cancelled(client, venue, 'lost')
  with pytest.raises(NetworkError):
    await reply(client, 'b')
  assert await reply(client, 'c') == 'c'


async def test_a_silent_server_does_not_delay_the_error(client: Client):
  client.timeout = timedelta(seconds=0.2)
  with pytest.raises(NetworkError, match='No reply'):
    await asyncio.wait_for(client.request('mute'), TIMEOUT)


async def test_a_reply_right_before_a_drop_counts(client: Client, venue: Venue):
  venue.release.set()
  assert await asyncio.wait_for(client.request('last'), TIMEOUT) == 'last'
