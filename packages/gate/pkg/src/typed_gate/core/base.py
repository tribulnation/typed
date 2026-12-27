"""Construction and lifecycle of the root client."""

from typing_extensions import Self
from dataclasses import dataclass

from .auth import resolve_credentials
from .hosts import LIVE, TESTNET
from .transport.client import GateClient


@dataclass(kw_only=True, frozen=True)
class ClientBase:
  """Owns the transport that every section of the client shares."""

  client: GateClient

  @classmethod
  def new(
    cls,
    *,
    api_key: str | None = None,
    api_secret: str | None = None,
    public: bool = False,
    testnet: bool = False,
    validate: bool = True,
  ) -> Self:
    """Create a client.

    Args:
      api_key: API key; read from `GATE_API_KEY` when omitted.
      api_secret: API secret; read from `GATE_API_SECRET` when omitted.
      public: Use only public endpoints and channels, without credentials.
      testnet: Use the testnet, which needs its own API key and only has some products.
      validate: Validate responses.

    Raises:
      AuthError: `public` is false and a credential is missing.

    References:
      - [Gate API documentation](https://www.gate.com/docs/developers/apiv4/en/)
    """
    credentials = (
      None if public else resolve_credentials(api_key=api_key, api_secret=api_secret)
    )
    return cls(
      client=GateClient.new(
        TESTNET if testnet else LIVE, credentials=credentials, validate=validate
      )
    )

  async def __aenter__(self) -> Self:
    await self.client.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    await self.client.__aexit__(exc_type, exc_value, traceback)
