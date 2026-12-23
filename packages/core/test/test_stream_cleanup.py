"""Cancellation and unsubscribe must finish every task created by stream reads."""

import asyncio
from dataclasses import dataclass, field
from datetime import timedelta
from unittest.mock import Mock

import pytest
import websockets

from typed_core.exceptions import NetworkError
from typed_core.ws.socket import Context
from typed_core.ws.streams import Streams
from typed_core.ws.streams_rpc import StreamsRpc

pytestmark = pytest.mark.asyncio


class FakeStreams(Streams[int, None, None, None]):
  """Real stream lifecycle with no wire requests or incoming messages."""

  async def request_subscription(self, channel: str, params=None):
    """Acknowledge subscription immediately."""

  async def request_unsubscription(self, channel: str, params=None):
    """Acknowledge unsubscribe immediately."""

  def parse_msg(self, msg: str | bytes):
    """No wire messages are used by these deterministic tests."""


class FakeStreamsRpc(StreamsRpc[int, int, int, None, None, None]):
  """Real combined RPC/stream lifecycle with no wire requests."""

  async def request_subscription(self, channel: str, params=None):
    """Acknowledge subscription immediately."""

  async def request_unsubscription(self, channel: str, params=None):
    """Acknowledge unsubscribe immediately."""

  async def rpc_send(self, id: int, req: int, /):
    """No RPC calls are needed for these subscription tests."""

  def parse_msg(self, msg: str | bytes, /):
    """No wire messages are used by these deterministic tests."""


async def background():
  """Represent an idle transport task without opening a connection."""
  await asyncio.Event().wait()


def context() -> Context:
  """Build an already-open connection with independently owned transport tasks."""
  connection = Mock(spec=websockets.ClientConnection)
  connection.state = websockets.State.OPEN
  return Context(
    ws=connection,
    listener=asyncio.create_task(background()),
    pinger=asyncio.create_task(background()),
  )


async def cleanup(baseline: set[asyncio.Task]):
  """Clean test-owned tasks even when an assertion reproduces an actual leak."""
  tasks = asyncio.all_tasks() - baseline
  for task in tasks:
    task.cancel()
  await asyncio.gather(*tasks, return_exceptions=True)


@pytest.mark.parametrize('client_class', [FakeStreams, FakeStreamsRpc])
@pytest.mark.parametrize('ending', ['cancel', 'unsubscribe', 'transport_failure'])
async def test_ending_stream_read_finishes_pending_queue_get(
  client_class, ending, monkeypatch
):
  """Every way out of a waiting stream read releases its Queue.get helper task."""
  baseline = asyncio.all_tasks()
  client = client_class(url='wss://example.invalid')
  ctx = context()
  client.ctx_future.set_result(ctx)
  try:
    stream = await client.subscribe('book')
    queue = client.subscriptions['book']
    original_get = queue.get
    started = asyncio.Event()
    getter = None

    async def get():
      """Observe the actual helper task created by the concrete stream primitive."""
      nonlocal getter
      getter = asyncio.current_task()
      started.set()
      return await original_get()

    monkeypatch.setattr(queue, 'get', get)
    before_read = asyncio.all_tasks()
    receiver = asyncio.create_task(anext(aiter(stream)))
    await started.wait()
    if ending == 'cancel':
      receiver.cancel()
      expected = asyncio.CancelledError
    elif ending == 'unsubscribe':
      await stream.unsubscribe()
      expected = StopAsyncIteration
    else:
      # A closed connection is a network failure, not a cancellation of the reader.
      ctx.listener.cancel()
      expected = NetworkError
    with pytest.raises(expected):
      await receiver
    assert getter is not None and getter.done()
    assert not asyncio.all_tasks() - before_read
    if ending == 'cancel':
      assert not ctx.listener.done() and not ctx.pinger.done()
  finally:
    await cleanup(baseline)


async def test_socket_wait_cancellation_finishes_its_owned_awaitable():
  """Cancelling Socket.wait cancels and joins its request wrapper, not the socket."""
  baseline = asyncio.all_tasks()
  client = FakeStreams(url='wss://example.invalid')
  ctx = context()
  started, finished = asyncio.Event(), asyncio.Event()

  async def request():
    """Represent a blocked request with observable cancellation cleanup."""
    started.set()
    try:
      await asyncio.Event().wait()
    finally:
      finished.set()

  try:
    before_wait = asyncio.all_tasks()
    waiter = asyncio.create_task(client.wait(request(), ctx=ctx))
    await started.wait()
    waiter.cancel()
    with pytest.raises(asyncio.CancelledError):
      await waiter
    assert finished.is_set()
    assert not asyncio.all_tasks() - before_wait
    assert not ctx.listener.done() and not ctx.pinger.done()
  finally:
    await cleanup(baseline)


@pytest.mark.parametrize('client_class', [FakeStreams, FakeStreamsRpc])
async def test_normal_stream_reads_keep_values_and_unsubscribe_cleanly(client_class):
  """Joining completed helper tasks preserves normal multi-message iteration."""
  baseline = asyncio.all_tasks()
  client = client_class(url='wss://example.invalid')
  ctx = context()
  client.ctx_future.set_result(ctx)
  try:
    stream = await client.subscribe('book')
    before_read = asyncio.all_tasks()
    queue = client.subscriptions['book']
    for value in (1, 2):
      queue.put_nowait(value)
      assert await anext(aiter(stream)) == value
    await stream.unsubscribe()
    with pytest.raises(StopAsyncIteration):
      await anext(aiter(stream))
    assert not asyncio.all_tasks() - before_read
    assert not ctx.listener.done() and not ctx.pinger.done()
  finally:
    await cleanup(baseline)


@dataclass
class Recording:
  """Record the requests, and optionally cancel the subscriber as one is answered."""

  error: Exception | None = field(default=None, kw_only=True)
  """Raised by every unsubscribe."""
  requests: list[str] = field(default_factory=list, init=False)
  answered: asyncio.Event = field(default_factory=asyncio.Event, init=False)
  subscriber: asyncio.Task | None = field(default=None, init=False)

  async def request_subscription(self, channel: str, params=None):
    """Acknowledge once `answered` is set, cancelling the subscriber in the same step."""
    self.requests.append(f'subscribe {channel}')
    await self.answered.wait()
    if self.subscriber is not None:
      self.subscriber.cancel()

  async def request_unsubscription(self, channel: str, params=None):
    """Acknowledge immediately, or fail."""
    self.requests.append(f'unsubscribe {channel}')
    if self.error is not None:
      raise self.error


@dataclass
class RecordingStreams(Recording, FakeStreams):
  """`Streams` with recorded requests."""


@dataclass
class RecordingStreamsRpc(Recording, FakeStreamsRpc):
  """`StreamsRpc` with recorded requests."""


both = pytest.mark.parametrize('client_class', [RecordingStreams, RecordingStreamsRpc])


async def subscribe(client: RecordingStreams | RecordingStreamsRpc):
  """Subscribe to a channel whose wire name differs from its local one."""
  return await client.subscribe('book', request_channel='wire.book')


@both
@pytest.mark.parametrize('error', [None, ValueError('refused'), NetworkError('dropped')])
async def test_subscribe_cancelled_after_its_reply_is_undone(client_class, error):
  """The venue has the subscription and the caller has no stream, so it is unsubscribed."""
  baseline = asyncio.all_tasks()
  client = client_class(url='wss://example.invalid', error=error)
  client.ctx_future.set_result(context())
  try:
    client.subscriber = asyncio.create_task(subscribe(client))
    client.answered.set()
    with pytest.raises(asyncio.CancelledError):
      await client.subscriber
    assert client.requests == ['subscribe wire.book', 'unsubscribe wire.book']
    assert not client.subscriptions
  finally:
    await cleanup(baseline)


@both
async def test_subscribe_cancelled_before_its_reply_sends_nothing_more(client_class):
  """An unanswered request is left to the client: its reply could be taken for another's."""
  baseline = asyncio.all_tasks()
  client = client_class(url='wss://example.invalid')
  client.ctx_future.set_result(context())
  try:
    subscriber = asyncio.create_task(subscribe(client))
    while not client.requests:
      await asyncio.sleep(0)
    subscriber.cancel()
    with pytest.raises(asyncio.CancelledError):
      await subscriber
    assert client.requests == ['subscribe wire.book']
    assert not client.subscriptions
  finally:
    await cleanup(baseline)


@both
async def test_undoing_a_cancelled_subscribe_is_bounded(client_class, monkeypatch):
  """A venue that never answers the unsubscribe does not hold up the cancellation."""
  baseline = asyncio.all_tasks()
  client = client_class(url='wss://example.invalid', timeout=timedelta(milliseconds=20))
  client.ctx_future.set_result(context())
  monkeypatch.setattr(client, 'request_unsubscription', lambda *_: background())
  try:
    client.subscriber = asyncio.create_task(subscribe(client))
    client.answered.set()
    done, _ = await asyncio.wait([client.subscriber], timeout=5)
    assert done and client.subscriber.cancelled()
    assert not client.subscriptions
  finally:
    await cleanup(baseline)
