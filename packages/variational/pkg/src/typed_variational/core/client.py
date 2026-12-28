"""`ClientBase`: what the `Variational` root inherits, and the two clients its groups share."""

from typing_extensions import Self
from dataclasses import dataclass
import os

from .auth import Credentials
from .environments import ENVIRONMENTS, Environment
from .exc import AuthError, BadRequest
from .transport.http import HttpRpcClient, SignedHttpRpcClient


@dataclass(kw_only=True)
class ClientBase:
  """The shared clients of one Variational account.

  Nothing connects until first use; `async with client:` closes everything on exit.
  """

  api: SignedHttpRpcClient
  """Trading API client."""
  legacy_client: HttpRpcClient
  """Legacy read-only API client."""

  @classmethod
  def new(
    cls,
    *,
    environment: Environment = 'mainnet',
    private_key: str | None = None,
    public: bool = False,
    validate: bool = True,
  ) -> Self:
    """Build a client. The trading API needs an API key for every call, market data
    included; without one, only `legacy.stats` works.

    Args:
      environment: Environment to talk to. Each has its own API keys.
      private_key: Private half of the API key, in hex. Read from `VARIATIONAL_PRIVATE_KEY`
        when omitted, or `VARIATIONAL_TESTNET_PRIVATE_KEY` on testnet.
      public: Use no API key, and read none from the environment.
      validate: Validate responses by default.

    Raises:
      AuthError: `public` is false and there is no private key, or it is malformed.
      BadRequest: `environment` is not a known one.
    """
    profile = ENVIRONMENTS.get(environment)
    if profile is None:
      raise BadRequest(
        f'Unknown environment {environment!r}: one of {", ".join(map(repr, ENVIRONMENTS))}'
      )
    if public:
      credentials = None
    elif key := private_key or os.environ.get(profile.private_key_variable):
      credentials = Credentials.parse(key, environment=environment)
    else:
      raise AuthError(
        f'No API key: pass `private_key`, set {profile.private_key_variable}, or build '
        'with `public=True`'
      )
    return cls(
      api=SignedHttpRpcClient(
        base_url=profile.api_url, credentials=credentials, validate=validate
      ),
      legacy_client=HttpRpcClient(base_url=profile.legacy_url, validate=validate),
    )

  async def __aenter__(self) -> Self:
    """Take ownership of the connections. Nothing connects yet."""
    await self.api.__aenter__()
    await self.legacy_client.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    """Close both connection pools."""
    try:
      await self.api.__aexit__(exc_type, exc_value, traceback)
    finally:
      await self.legacy_client.__aexit__(exc_type, exc_value, traceback)
