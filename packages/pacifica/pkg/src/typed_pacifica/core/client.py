"""`ClientBase`: what the `Pacifica` root inherits, and the two clients every group shares."""

from typing_extensions import Self
from dataclasses import dataclass
import os

from .auth import Credentials, resolve_credentials
from .exc import BadRequest
from .networks import NETWORKS, Network, NetworkProfile
from .transport.api import ApiClient
from .transport.ws import SocketConnection, SocketStreamClient


@dataclass(kw_only=True)
class ClientBase:
  """The shared clients of one Pacifica account.

  Nothing connects until first use; `async with client:` closes everything on exit.
  """

  network: NetworkProfile
  """The deployment this client talks to."""
  api: ApiClient
  """Request/reply client, over REST and the WebSocket."""
  streams_client: SocketStreamClient
  """WebSocket streams client, owner of the one WebSocket connection."""

  @classmethod
  def new(
    cls,
    *,
    network: Network = 'mainnet',
    account: str | None = None,
    private_key: str | None = None,
    api_key: str | None = None,
    public: bool = False,
    validate: bool = True,
  ) -> Self:
    """Build a client. With a `private_key` it can trade, with only an `account` it can
    read that account, and with `public=True` it reads market data, and any account whose
    address you pass to the call.

    Omitted arguments are read from the environment: `PACIFICA_ACCOUNT`,
    `PACIFICA_PRIVATE_KEY` and `PACIFICA_API_KEY`, or `PACIFICA_TESTNET_*` on testnet.

    Args:
      network: Deployment to talk to.
      account: Address of the account, Solana or EVM. Defaults to the private key's own.
      private_key: Key that signs: the account's own, or an agent key bound to it. Base58
        for a Solana key, `0x` hex for an EVM one.
      api_key: Pacifica API key, for higher rate limits, on public clients too. It gives no
        access by itself.
      public: Use no account, and read none from the environment.
      validate: Validate responses by default.

    Raises:
      AuthError: No account or key was found (and `public` is false), or the key is
        malformed.
      BadRequest: `network` is not a known deployment.
    """
    profile = NETWORKS.get(network)
    if profile is None:
      raise BadRequest(
        f'Unknown network {network!r}: one of {", ".join(map(repr, NETWORKS))}'
      )
    if public:
      credentials = Credentials()
    else:
      credentials = resolve_credentials(
        profile=profile, account=account, private_key=private_key
      )
    api_key = api_key or os.environ.get(f'{profile.env_prefix}_API_KEY')
    headers = {'PF-API-KEY': api_key} if api_key else {}
    socket = SocketConnection(profile.ws_url, headers=headers)
    return cls(
      network=profile,
      api=ApiClient(
        base_url=profile.api_url,
        socket=socket,
        credentials=credentials,
        headers=headers,
        validate=validate,
      ),
      streams_client=SocketStreamClient(
        socket=socket, credentials=credentials, validate=validate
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
