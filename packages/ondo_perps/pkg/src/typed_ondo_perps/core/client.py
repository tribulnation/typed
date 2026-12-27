"""`ClientBase`: what the `OndoPerps` root inherits, and the two clients every group shares."""

from typing_extensions import Self
from dataclasses import dataclass

from .auth import Credentials
from .transport.api import ApiClient
from .transport.ws import SocketConnection, SocketStreamClient


@dataclass(kw_only=True)
class ClientBase:
  """The shared clients of one Ondo Perps account.

  Nothing connects until first use; `async with client:` closes everything on exit.
  """

  api: ApiClient
  """REST client."""
  streams_client: SocketStreamClient
  """WebSocket client, owner of the one connection."""

  @classmethod
  def new(
    cls,
    *,
    api_key: str | None = None,
    api_secret: str | None = None,
    token: str | None = None,
    sandbox: bool = False,
    public: bool = False,
    validate: bool = True,
  ) -> Self:
    """Build a client.

    Without credentials, the API key is read from the environment: `ONDO_PERPS_API_KEY` and
    `ONDO_PERPS_API_SECRET`, or `ONDO_PERPS_SANDBOX_*` for the sandbox.

    Args:
      api_key: Id of the API key, with its `ondoKeyId_` prefix.
      api_secret: Secret of the API key, with its `ondoApiSecret_` prefix.
      token: Token of a wallet login (`auth.complete_login`), only used by the calls that
        refuse API keys, such as `api_keys.create`.
      sandbox: Use the sandbox, which has its own accounts and API keys.
      public: Use no credentials, and read none from the environment.
      validate: Validate responses by default.

    Raises:
      AuthError: No credentials were found, and `public` is false.
    """
    environment = 'ondoperps-sandbox' if sandbox else 'ondoperps'
    if public:
      credentials = Credentials()
    else:
      credentials = Credentials.resolve(
        api_key=api_key,
        api_secret=api_secret,
        token=token,
        prefix='ONDO_PERPS_SANDBOX' if sandbox else 'ONDO_PERPS',
      )
    return cls(
      api=ApiClient(
        base_url=f'https://api.{environment}.xyz',
        credentials=credentials,
        validate=validate,
      ),
      streams_client=SocketStreamClient(
        socket=SocketConnection(
          f'wss://api.{environment}.xyz/ws', api_key=credentials.api_key
        ),
        validate=validate,
      ),
    )

  async def __aenter__(self) -> Self:
    """Take ownership of the connections. Nothing connects yet."""
    await self.api.__aenter__()
    await self.streams_client.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    """Close the WebSocket, ending every stream, and the REST connection pool."""
    try:
      await self.streams_client.__aexit__(exc_type, exc_value, traceback)
    finally:
      await self.api.__aexit__(exc_type, exc_value, traceback)
