"""Construction and lifecycle of the root client."""

from typing_extensions import Self
from dataclasses import dataclass

from .auth import resolve_credentials
from .regions import Region
from .transport.client import BackpackClient


@dataclass(kw_only=True, frozen=True)
class ClientBase:
  """Owns the transport that every section of the client shares."""

  client: BackpackClient

  @classmethod
  def new(
    cls,
    *,
    api_secret: str | None = None,
    public: bool = False,
    region: Region = 'global',
    validate: bool = True,
  ) -> Self:
    """Create a client.

    Args:
      api_secret: API secret; read from `BACKPACK_API_SECRET` when omitted. The API key is
        derived from it.
      public: Use only public endpoints and streams, without credentials.
      region: Region where the account was registered.
      validate: Validate responses.

    Raises:
      AuthError: `public` is false and the secret is missing or malformed.

    References:
      - [Backpack API documentation](https://docs.backpack.exchange/)
    """
    credentials = None if public else resolve_credentials(api_secret)
    return cls(
      client=BackpackClient.new(
        region=region, credentials=credentials, validate=validate
      )
    )

  async def __aenter__(self) -> Self:
    await self.client.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    await self.client.__aexit__(exc_type, exc_value, traceback)
