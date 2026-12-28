"""What the `Phoenix` root inherits: its construction, and the clients its groups share."""

from typing_extensions import Self, TypedDict
from dataclasses import dataclass
from datetime import timedelta
import os

from typed_core.http import HttpClient

from ..contract import Contract
from .auth import Credentials, Session, resolve_credentials
from .node import Node
from .transactions import Transactions
from .transport.http import RestClient
from .transport.ws import SessionConnection, SocketConnection, SocketStreamClient

API_URL = 'https://perp-api.phoenix.trade'
ARCHIVE_URL = 'https://phoenixcdn.trade/history/v1'
WS_URL = 'wss://perp-api.phoenix.trade/v1/ws'


class Urls(TypedDict, total=False):
  """URL overrides, for a proxy or a test server."""

  api: str
  """REST API, default `https://perp-api.phoenix.trade`."""
  archive: str
  """Historical files, default `https://phoenixcdn.trade/history/v1`."""
  ws: str
  """WebSocket, default `wss://perp-api.phoenix.trade/v1/ws`."""


@dataclass(kw_only=True)
class ClientBase:
  """The shared clients of one wallet. Nothing connects until first use."""

  credentials: Credentials
  http: HttpClient
  """The connection pool of every HTTP call."""
  api: RestClient
  archive: RestClient
  streams_client: SocketStreamClient
  contract: Contract
  """Builds the instructions of the Phoenix program, and reads its state."""
  transactions: Transactions
  """Signs instructions, sends them, and tells how they ended."""

  @classmethod
  def new(
    cls,
    *,
    private_key: str | None = None,
    authority: str | None = None,
    rpc_url: str | None = None,
    public: bool = False,
    timeout: float = 5.0,
    validate: bool = True,
    urls: Urls | None = None,
  ) -> Self:
    """Create a client. With a `private_key` it trades and logs in, with only an `authority`
    it reads, and with `public=True` it uses no wallet.

    Args:
      private_key: The wallet's Solana keypair, in base58.
      authority: Address of the wallet that owns the trader account; the key's own by
        default. Without either, both are read from `PHOENIX_PRIVATE_KEY` and
        `PHOENIX_AUTHORITY`.
      rpc_url: URL of a Solana node, for `transactions` and the reads of `contract`. Read from
        `PHOENIX_RPC_URL` by default.
      public: Use no wallet, and read nothing from the environment.
      timeout: Seconds to wait for each HTTP reply, WebSocket connection and subscription.
      validate: Validate responses by default.
      urls: URL overrides.

    Raises:
      AuthError: `public` is false and there is no wallet, or the key is malformed.
      ValueError: `public` is true and a wallet was passed.
    """
    if not public:
      credentials = resolve_credentials(private_key=private_key, authority=authority)
      rpc_url = rpc_url or os.environ.get('PHOENIX_RPC_URL')
    elif private_key is None and authority is None:
      credentials = Credentials()
    else:
      raise ValueError('A public client takes no `private_key` or `authority`')
    urls = urls or {}
    api_url, ws_url = urls.get('api', API_URL), urls.get('ws', WS_URL)
    http = HttpClient(timeout=timeout)
    session = Session(base_url=api_url, http=http, key=credentials.key)
    ws_timeout = timedelta(seconds=timeout)
    node = Node(url=rpc_url, http=http)
    return cls(
      credentials=credentials,
      http=http,
      api=RestClient(base_url=api_url, http=http, session=session, validate=validate),
      archive=RestClient(
        base_url=urls.get('archive', ARCHIVE_URL), http=http, validate=validate
      ),
      streams_client=SocketStreamClient(
        public=SocketConnection(ws_url, timeout=ws_timeout),
        whole=SocketConnection(ws_url, timeout=ws_timeout),
        private=SessionConnection(ws_url, timeout=ws_timeout, session=session),
        validate=validate,
      ),
      contract=Contract(
        authority=credentials.authority, signer=credentials.signer, node=node
      ),
      transactions=Transactions(key=credentials.key, node=node),
    )

  async def __aenter__(self) -> Self:
    """Take ownership of the connections."""
    await self.http.__aenter__()
    await self.streams_client.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    """Close every connection, ending every stream."""
    try:
      await self.streams_client.__aexit__(exc_type, exc_value, traceback)
    finally:
      await self.http.__aexit__(exc_type, exc_value, traceback)
