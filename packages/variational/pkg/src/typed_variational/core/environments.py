"""Variational's environments: mainnet and testnet."""

from typing_extensions import Literal, TypeAliasType
from dataclasses import dataclass

Environment = TypeAliasType('Environment', Literal['mainnet', 'testnet'])
"""A Variational environment. Its name is part of what every request signs."""


@dataclass(frozen=True, kw_only=True)
class EnvironmentProfile:
  """Hosts and credentials variable of one environment."""

  api_url: str
  """Base URL of the trading API."""
  legacy_url: str
  """Base URL of the legacy read-only API."""
  private_key_variable: str
  """Environment variable the API key's private key is read from."""


ENVIRONMENTS: dict[Environment, EnvironmentProfile] = {
  'mainnet': EnvironmentProfile(
    api_url='https://api.omni.variational.io',
    legacy_url='https://omni-client-api.prod.ap-northeast-1.variational.io',
    private_key_variable='VARIATIONAL_PRIVATE_KEY',
  ),
  'testnet': EnvironmentProfile(
    api_url='https://api.omni.testnet.variational.io',
    legacy_url='https://omni-client-api.testnet.ap-northeast-1.variational.io',
    private_key_variable='VARIATIONAL_TESTNET_PRIVATE_KEY',
  ),
}
"""Every environment, by name."""
