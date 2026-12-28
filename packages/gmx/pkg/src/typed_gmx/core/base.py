"""The client's construction, and the base its generated root class extends.

The root binds one chain. Five surfaces hang off it, each with one transport, built here
and forwarded to its group of endpoints: `api` and `oracle` (HTTP), `indexer` (GraphQL),
`contracts` (the user's node) and `streams` (WebSocket). `transactions` signs and sends
what `contracts` builds, through the same node.
"""

from typing_extensions import Self, TypedDict
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import timedelta
import asyncio

from typed_core.http import HttpClient

from .auth import Wallet, resolve_account
from .chains import Chain, deployment_of
from .node import Node
from .signing import Signing
from .transport.contract import NodeContractClient
from .transport.indexer import HttpIndexerClient
from .transport.rest import HttpRestClient
from .transport.stream import SocketStreamClient, StreamSocket
from .transactions import Transactions


class Urls(TypedDict, total=False):
  """Hosts to use in place of the chain's own: another GMX host, a proxy or a test server."""

  api: str
  """GMX API host, without a version: `https://arbitrum.gmxapi.ai`."""
  oracle: str
  """Oracle API host."""
  indexer: str
  """The indexer's GraphQL URL."""
  stream: str
  """The stream's WebSocket URL."""


@dataclass(kw_only=True, frozen=True)
class GMXBase(Signing):
  """Base of the `GMX` root: the chain, the wallet and every surface's transport."""

  chain: Chain
  api_client: HttpRestClient
  oracle_client: HttpRestClient
  indexer_client: HttpIndexerClient
  contracts_client: NodeContractClient
  streams_client: SocketStreamClient
  transactions: Transactions
  """Signs and sends the transactions that `contracts` builds, through `rpc_url`."""

  @classmethod
  def new(
    cls,
    private_key: Wallet | None = None,
    *,
    chain: Chain = 'arbitrum',
    rpc_url: str | None = None,
    public: bool = False,
    validate: bool = True,
    urls: Urls | None = None,
    timeout: float = 65.0,
    ws_timeout: float = 10.0,
  ) -> Self:
    """Create a GMX client for one chain.

    Every read is public. The wallet only signs, and its key is never sent.

    Args:
      private_key: The wallet's private key or `eth_account` account, read from
        `GMX_PRIVATE_KEY` when not passed.
      chain: The chain to use. Only Arbitrum and its testnet have streams.
      rpc_url: JSON-RPC URL of a node of `chain`, for reads under `contracts` and for
        `transactions`.
      public: Build without a wallet, for reads. The environment is not read.
      validate: Validate responses by default.
      urls: Hosts to use in place of the chain's own. Submit an order to the host that
        prepared it: GMX's hosts do not share their records.
      timeout: HTTP timeout, in seconds. GMX itself gives up after 60: with less, a `submit` that
        it answers can end as a `NetworkError`.
      ws_timeout: Timeout of the WebSocket handshake and of each subscription, in seconds.

    Raises:
      AuthError: `public` is false and no wallet was found, or its key is invalid.
      ValueError: `chain` is unknown, or `public` is true and a wallet was passed.
    """
    deployment = deployment_of(chain)
    account = resolve_account(private_key, public=public)
    urls = urls or {}
    stream_url = urls.get('stream', deployment.stream_url)
    socket = None
    if stream_url is not None:
      socket = StreamSocket(stream_url, timeout=timedelta(seconds=ws_timeout))
    node = Node(url=rpc_url, http=HttpClient(timeout=timeout))
    return cls(
      chain=chain,
      deployment=deployment,
      account=account,
      api_client=HttpRestClient(
        base_url=urls.get('api', deployment.api_url),
        http=HttpClient(timeout=timeout),
        validate=validate,
      ),
      oracle_client=HttpRestClient(
        base_url=urls.get('oracle', deployment.oracle_url),
        http=HttpClient(timeout=timeout),
        validate=validate,
      ),
      indexer_client=HttpIndexerClient(
        url=urls.get('indexer', deployment.indexer_url),
        chain_id=deployment.chain_id,
        http=HttpClient(timeout=timeout),
        validate=validate,
      ),
      contracts_client=NodeContractClient(
        node=node,
        contracts=deployment.contracts,
        validate=validate,
      ),
      streams_client=SocketStreamClient(socket=socket, validate=validate),
      transactions=Transactions(account=account, deployment=deployment, node=node),
    )

  @property
  def transports(self) -> tuple[AbstractAsyncContextManager[object], ...]:
    """Every surface's transport."""
    return (
      self.api_client,
      self.oracle_client,
      self.indexer_client,
      self.contracts_client,
      self.streams_client,
    )

  async def __aenter__(self) -> Self:
    """Take ownership of the transports. Each connects on its first use."""
    for transport in self.transports:
      await transport.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    """Close every transport, even when one fails to close."""
    results = await asyncio.gather(
      *(t.__aexit__(exc_type, exc_value, traceback) for t in self.transports),
      return_exceptions=True,
    )
    for result in results:
      if isinstance(result, BaseException):
        raise result
