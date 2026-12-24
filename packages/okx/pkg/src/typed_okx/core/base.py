"""Construction and lifecycle of the root client."""

from typing_extensions import Self
from dataclasses import dataclass

from .auth import resolve_credentials
from .sites import Site
from .transport.client import OkxClient


@dataclass(kw_only=True, frozen=True)
class ClientBase:
  """Owns the transport that every section of the client shares."""

  client: OkxClient

  @classmethod
  def new(
    cls,
    *,
    api_key: str | None = None,
    api_secret: str | None = None,
    passphrase: str | None = None,
    public: bool = False,
    site: Site = 'global',
    demo: bool = False,
    validate: bool = True,
  ) -> Self:
    """Create a client.

    Args:
      api_key: API key; read from `OKX_API_KEY` when omitted.
      api_secret: API secret; read from `OKX_API_SECRET` when omitted.
      passphrase: API key passphrase; read from `OKX_PASSPHRASE` when omitted.
      public: Use only public endpoints and channels, without credentials.
      site: Site where the account was registered. An API key only works on its own site.
      demo: Use demo trading, which needs its own API key.
      validate: Validate responses.

    Raises:
      AuthError: `public` is false and a credential is missing.

    References:
      - [OKX API documentation](https://www.okx.com/docs-v5/en/)
    """
    credentials = (
      None
      if public
      else resolve_credentials(
        api_key=api_key, api_secret=api_secret, passphrase=passphrase
      )
    )
    return cls(
      client=OkxClient.new(
        site=site, demo=demo, credentials=credentials, validate=validate
      )
    )

  async def __aenter__(self) -> Self:
    await self.client.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    await self.client.__aexit__(exc_type, exc_value, traceback)
