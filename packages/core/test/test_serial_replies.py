"""Replies without an identifier stay paired with their requests."""

from dataclasses import dataclass, field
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

  async def send(self, msg: object):
    ws = await self.ws
    await ws.send(json.dumps(msg))

  def parse_msg(self, msg: str | bytes):
    self.replies.put_nowait(json.loads(msg))

  async def request_subscription(self, channel, params=None):
    return await self.request(channel)

  async def request_unsubscription(self, channel, params=None):
    return await self.request(channel)


@dataclass
class Venue:
  """Echoes each request once `release` is set, or drops the connection on `drop`."""

  release: asyncio.Event = field(default_factory=asyncio.Event)
  received: asyncio.Queue = field(default_factory=asyncio.Queue)

  async def handle(self, conn: ServerConnection):
    async for msg in conn:
      self.received.put_nowait(msg)
      if json.loads(msg) == 'drop':
        return
      await self.release.wait()
      await conn.send(msg)


@pytest_asyncio.fixture
async def venue():
  yield Venue()


@pytest_asyncio.fixture
async def client(venue: Venue):
  async with serve(venue.handle, '127.0.0.1', 0) as server:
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


async def test_a_request_that_outlives_its_connection(client: Client, venue: Venue):
  waiting = asyncio.ensure_future(client.request('a'))
  await venue.received.get()
  client.connection_closed(await client.ctx)
  venue.release.set()
  assert await asyncio.wait_for(waiting, TIMEOUT) == 'a'
  assert await reply(client, 'b') == 'b'
