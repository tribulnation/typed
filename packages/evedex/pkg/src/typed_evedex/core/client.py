"""The root's hand-written base: credentials, transports and lifecycle."""

from typing_extensions import Self
from dataclasses import dataclass, field
from datetime import timedelta
import asyncio

from typed_core.http import HttpClient

from .auth import Credentials, DelegateAuthorization, Session, resolve_credentials
from .environments import ENVIRONMENTS, Environment, EnvironmentProfile
from .transport.http import HttpRpcClient
from .transport.ws import SocketStreamClient


@dataclass(kw_only=True)
class ClientBase:
  """Builds and owns one transport per surface: the three REST services share one
  connection pool and one wallet session; the WebSocket connects lazily.

  The generated root (`Evedex`) composes each surface over the matching field.
  """

  exchange_client: HttpRpcClient = field(repr=False)
  """Exchange (`trading-api`) REST transport; takes the API key."""
  auth_client: HttpRpcClient = field(repr=False)
  """Auth (`auth-api`) REST transport; session only."""
  market_data_client: HttpRpcClient = field(repr=False)
  """Market-data (`market-data-api`) REST transport; session only."""
  streams_client: SocketStreamClient = field(repr=False)
  """Centrifugo WebSocket transport."""
  credentials: Credentials | None = field(default=None, repr=False)
  http: HttpClient = field(default_factory=HttpClient, repr=False)
  """The connection pool every REST surface shares, owned by this root."""

  @classmethod
  def new(
    cls,
    *,
    env: Environment | EnvironmentProfile = 'prod',
    private_key: str | None = None,
    api_key: str | None = None,
    delegate_private_key: str | None = None,
    owner_address: str | None = None,
    stream_session: Session | None = None,
    address: str | None = None,
    public: bool = False,
    validate: bool = True,
    timeout: timedelta = timedelta(seconds=10),
    http: HttpClient | None = None,
  ) -> Self:
    """Build a client.

    Credentials default to environment variables under the environment's prefix
    (`EVEDEX_` on prod, `EVEDEX_DEMO_` on demo): `PRIVATE_KEY`, `API_KEY`, `ADDRESS`.

    Args:
      env: `prod` (evedex.com), `demo` (evedex.io), or a custom profile.
      private_key: Wallet private key: signs in, signs orders, opens private channels.
      api_key: API key: private Exchange REST reads without a wallet. Preferred over the
        wallet's session on the services that accept it.
      address: Expected wallet address, checked against the key's in owner mode.
      delegate_private_key: Explicit authorized One-Click Trading key; never logs in.
      owner_address: Expected wallet field from the API key's exchange account.
        Both delegate fields require an explicit api_key and disable environment fallback.
      stream_session: Externally provisioned owner session for delegate private streams.
        It must use this environment and contain no local signing key. It is tied to
        `owner_address`: private streams fail if its login is another wallet's.
      public: Build without credentials, for public data only.
      validate: Validate responses.
      timeout: HTTP request and WebSocket connect timeout. A passed `http` keeps its
        own request timeout.
      http: Shared HTTP client override, reused by every REST service and the wallet
        session; closed when this client exits.

    Raises:
      AuthError: `public` is false and no credential was passed or found.

    Examples:
      ```python
      from typed_evedex import Evedex

      async with Evedex.new(public=True) as client:
        info = await client.exchange.market.info()
      ```
    """
    profile = ENVIRONMENTS[env] if isinstance(env, str) else env
    credentials = resolve_credentials(
      profile,
      private_key=private_key,
      api_key=api_key,
      address=address,
      public=public,
      delegate_private_key=delegate_private_key,
      owner_address=owner_address,
    )
    if stream_session is not None:
      if http is not None and http is not stream_session.http:
        from .exc import AuthError

        raise AuthError('External stream session must share the client HTTP pool')
      http = stream_session.http
    if http is None:
      http = HttpClient(timeout=timeout.total_seconds())
    if stream_session is not None and (
      credentials is None
      or not credentials.delegated
      or stream_session.account is not None
      or stream_session.profile != profile
    ):
      from .exc import AuthError

      raise AuthError(
        'External stream sessions require delegate mode, matching environment and no owner key'
      )
    if stream_session is not None:
      assert credentials is not None and credentials.owner_address is not None
      if stream_session.owner_wallet is None:
        stream_session.owner_wallet = credentials.owner_address
      elif stream_session.owner_wallet.lower() != credentials.owner_address.lower():
        from .exc import AuthError

        raise AuthError('External stream session is tied to a different owner wallet')
    session = stream_session
    if (
      credentials is not None
      and credentials.account is not None
      and not credentials.delegated
    ):
      session = Session(account=credentials.account, profile=profile, http=http)

    authorization = (
      DelegateAuthorization(
        credentials=credentials, http=http, exchange_url=profile.exchange_url
      )
      if credentials is not None and credentials.delegated
      else None
    )

    def rest(base_url: str, *, accepts_api_key: bool) -> HttpRpcClient:
      """One REST service client over the shared pool and session."""
      return HttpRpcClient(
        base_url=base_url,
        http=http,
        credentials=credentials,
        delegate_authorization=authorization,
        session=session,
        chain_id=profile.chain_id,
        accepts_api_key=accepts_api_key,
        validate=validate,
      )

    return cls(
      exchange_client=rest(profile.exchange_url, accepts_api_key=True),
      auth_client=rest(profile.auth_url, accepts_api_key=False),
      market_data_client=rest(profile.market_data_url, accepts_api_key=False),
      streams_client=SocketStreamClient.new(
        profile.ws_url,
        prefix=profile.channel_prefix,
        session=session,
        validate=validate,
        timeout=timeout,
      ),
      credentials=credentials,
      http=http,
    )

  async def __aenter__(self) -> Self:
    """Open the shared HTTP pool and take ownership of the WebSocket (opened lazily)."""
    await self.http.__aenter__()
    try:
      await self.streams_client.__aenter__()
      if self.exchange_client.delegate_authorization is not None:
        await self.exchange_client.delegate_authorization.ensure()
    except BaseException:
      await self.__aexit__(None, None, None)
      raise
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    """Close the HTTP pool and the WebSocket, if one was opened."""
    await asyncio.gather(
      self.http.__aexit__(exc_type, exc_value, traceback),
      self.streams_client.__aexit__(exc_type, exc_value, traceback),
    )
