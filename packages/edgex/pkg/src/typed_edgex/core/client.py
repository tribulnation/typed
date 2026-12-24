"""The root client's base: its constructor and the transports it owns."""

from typing_extensions import Self
from dataclasses import dataclass

from typed_core.http import HttpClient

from .auth import resolve_credentials
from .transport.http import HttpRpcClient
from .transport.ws import SocketStreamClient

API_URL = 'https://edgex-prod-v2.edgex.exchange'
ASSET_URL = 'https://spot.edgex.exchange'
"""Host of the asset API: deposits and withdrawals."""
STREAM_URL = 'wss://edgex-quote-prod-v2.edgex.exchange'


@dataclass(kw_only=True)
class ClientBase:
  """Base of the root client."""

  http: HttpRpcClient
  """The main REST API."""
  asset_client: HttpRpcClient
  """The asset API."""
  streams_client: SocketStreamClient
  """The WebSocket streams."""

  @classmethod
  def new(
    cls,
    *,
    account_id: str | None = None,
    api_key: str | None = None,
    api_secret: str | None = None,
    passphrase: str | None = None,
    signer_private_key: str | None = None,
    wallet_private_key: str | None = None,
    public: bool = False,
    validate: bool = True,
  ) -> Self:
    """Build a client. Each credential falls back to an environment variable.

    Args:
      account_id: edgeX account id (`EDGEX_ACCOUNT_ID`).
      api_key: API key (`EDGEX_API_KEY`).
      api_secret: API secret (`EDGEX_API_SECRET`).
      passphrase: API passphrase (`EDGEX_PASSPHRASE`).
      signer_private_key: Key that signs orders and margin-mode changes
        (`EDGEX_SIGNER_PRIVATE_KEY`, read only when `api_key` comes from the environment
        too); other calls work without it.
      wallet_private_key: The account's wallet key, needed only for transfers and
        withdrawals. When unset, each of those calls reads `EDGEX_WALLET_PRIVATE_KEY`,
        and the client never keeps it.
      public: Skip credentials: market data and public streams only.
      validate: Validate responses by default.

    Raises:
      AuthError: `public` is false and a required credential is missing, or a key is malformed.

    References:
      - [Authentication](https://edgex-1.gitbook.io/edgeX-documentation/api-v2/authentication)
    """
    credentials = (
      None
      if public
      else resolve_credentials(
        account_id=account_id,
        api_key=api_key,
        api_secret=api_secret,
        passphrase=passphrase,
        signer_private_key=signer_private_key,
        wallet_private_key=wallet_private_key,
      )
    )
    http = HttpClient()
    return cls(
      http=HttpRpcClient(
        base_url=API_URL, http=http, credentials=credentials, validate=validate
      ),
      asset_client=HttpRpcClient(
        base_url=ASSET_URL, http=http, credentials=credentials, validate=validate
      ),
      streams_client=SocketStreamClient.new(
        STREAM_URL, credentials=credentials, validate=validate
      ),
    )

  async def __aenter__(self) -> Self:
    """Take ownership of the connections. Nothing connects yet."""
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    """Close every stream and the connection pool."""
    try:
      await self.streams_client.close()
    finally:
      await self.http.http.__aexit__(exc_type, exc_value, traceback)
