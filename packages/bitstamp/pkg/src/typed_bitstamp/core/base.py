"""Construction and lifecycle of the root client."""

from typing_extensions import Self
from dataclasses import dataclass

from .auth import resolve_credentials
from .transport.http import HttpRpcClient
from .transport.ws import BitstampSocket, SocketStreamClient

HTTP_URL = 'https://www.bitstamp.net'
SANDBOX_HTTP_URL = 'https://sandbox.bitstamp.net'
WS_URL = 'wss://ws.bitstamp.net'


@dataclass(kw_only=True, frozen=True)
class ClientBase:
  """Owns the connections that every section of the client shares."""

  client: HttpRpcClient
  streams_client: SocketStreamClient

  @classmethod
  def new(
    cls,
    *,
    api_key: str | None = None,
    api_secret: str | None = None,
    sub_account_id: str | None = None,
    public: bool = False,
    sandbox: bool = False,
    validate: bool = True,
  ) -> Self:
    """Create a client.

    Args:
      api_key: API key; read from `BITSTAMP_API_KEY` when omitted, or from
        `BITSTAMP_SANDBOX_API_KEY` in the sandbox.
      api_secret: API secret; read from `BITSTAMP_API_SECRET` when omitted, or from
        `BITSTAMP_SANDBOX_API_SECRET` in the sandbox.
      sub_account_id: Unique ID of the sub account to act on, for a key that covers several.
      public: Use only public endpoints and channels, without credentials.
      sandbox: Use Bitstamp's test environment, which needs its own API key and has no
        known WebSocket.
      validate: Validate responses.

    Raises:
      AuthError: `public` is false and a credential is missing.

    References:
      - [Bitstamp API documentation](https://www.bitstamp.net/api/)
    """
    credentials = (
      None
      if public
      else resolve_credentials(
        api_key=api_key,
        api_secret=api_secret,
        sub_account_id=sub_account_id,
        sandbox=sandbox,
      )
    )
    client = HttpRpcClient(
      base_url=SANDBOX_HTTP_URL if sandbox else HTTP_URL,
      credentials=credentials,
      validate=validate,
    )
    return cls(
      client=client,
      streams_client=SocketStreamClient(
        socket=None if sandbox else BitstampSocket(WS_URL),
        http=client,
        validate=validate,
      ),
    )

  async def __aenter__(self) -> Self:
    """Open the client. Both transports connect on first use."""
    await self.client.__aenter__()
    await self.streams_client.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    """Close both transports."""
    try:
      await self.streams_client.__aexit__(exc_type, exc_value, traceback)
    finally:
      await self.client.__aexit__(exc_type, exc_value, traceback)
