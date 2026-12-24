"""The root client, and the sections with their own endpoints and channels."""

from typing_extensions import Self
from dataclasses import dataclass

from .auth import resolve_credentials
from .transport.client import BingXClient


@dataclass(kw_only=True, frozen=True)
class SectionBase:
  """Base class for the sections that hold both request/reply endpoints and channels."""

  client: BingXClient


class ClientBase(SectionBase):
  """Owns the transport that every section of the client shares."""

  @classmethod
  def new(
    cls,
    *,
    api_key: str | None = None,
    api_secret: str | None = None,
    public: bool = False,
    demo: bool = False,
    validate: bool = True,
  ) -> Self:
    """Create a client.

    Args:
      api_key: API key; read from `BINGX_API_KEY` when omitted.
      api_secret: API secret; read from `BINGX_API_SECRET` when omitted.
      public: Use only public endpoints and channels, without credentials.
      demo: Use demo trading, with the same API key. BingX has it for USDT-M perpetuals
        only, so private calls to any section but `swap` and `listen_key` raise `AuthError`.
      validate: Validate responses.

    Raises:
      AuthError: `public` is false and a credential is missing.

    References:
      - [BingX API documentation](https://developers.bingx.com/api-docs/en?view=docs)
    """
    credentials = (
      None if public else resolve_credentials(api_key=api_key, api_secret=api_secret)
    )
    return cls(
      client=BingXClient.new(credentials=credentials, demo=demo, validate=validate)
    )

  async def __aenter__(self) -> Self:
    await self.client.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    await self.client.__aexit__(exc_type, exc_value, traceback)
