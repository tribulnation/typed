"""Pacifica's deployments: mainnet and testnet."""

from typing_extensions import Literal, TypeAliasType
from dataclasses import dataclass

Network = TypeAliasType('Network', Literal['mainnet', 'testnet'])
"""A Pacifica deployment."""


@dataclass(frozen=True, kw_only=True)
class NetworkProfile:
  """Hosts and environment variable prefix of one deployment."""

  api_url: str
  """REST base URL, including the `/api/v1` prefix."""
  ws_url: str
  """WebSocket URL, for both subscriptions and trading operations."""
  env_prefix: str
  """Prefix of the environment variables credentials are read from."""


NETWORKS: dict[Network, NetworkProfile] = {
  'mainnet': NetworkProfile(
    api_url='https://api.pacifica.fi/api/v1',
    ws_url='wss://ws.pacifica.fi/ws',
    env_prefix='PACIFICA',
  ),
  'testnet': NetworkProfile(
    api_url='https://test-api.pacifica.fi/api/v1',
    ws_url='wss://test-ws.pacifica.fi/ws',
    env_prefix='PACIFICA_TESTNET',
  ),
}
"""Every deployment, by name."""
