"""Backpack's regional hosts."""

from typing_extensions import Literal, TypeAliasType

Region = TypeAliasType('Region', Literal['global', 'eu'])
"""Where the account was registered: `global` (backpack.exchange) or `eu`
(eu.backpack.exchange)."""

HTTP_HOSTS: dict[Region, str] = {
  'global': 'https://api.backpack.exchange',
  'eu': 'https://api.eu.backpack.exchange',
}

WS_HOST = 'wss://ws.backpack.exchange'
"""Serves the streams of both regions."""
