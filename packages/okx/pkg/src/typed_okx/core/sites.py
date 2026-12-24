"""OKX's regional sites and the hosts each one is served from."""

from typing_extensions import Literal, TypeAliasType
from dataclasses import dataclass

Site = TypeAliasType('Site', Literal['global', 'eea', 'us', 'tr'])
"""Where the account was registered: `global` (www.okx.com), `eea` (my.okx.com), `us` for the
US and Australia (app.okx.com), or `tr` (tr.okx.com)."""


@dataclass(frozen=True, kw_only=True)
class Hosts:
  """Base URLs of one site, in either production or demo trading."""

  http: str
  ws: str


PRODUCTION: dict[Site, Hosts] = {
  'global': Hosts(http='https://openapi.okx.com', ws='wss://ws.okx.com'),
  'eea': Hosts(http='https://eea.okx.com', ws='wss://wseea.okx.com'),
  'us': Hosts(http='https://us.okx.com', ws='wss://wsus.okx.com'),
  'tr': Hosts(http='https://tr.okx.com', ws='wss://ws.okx.com'),
}

DEMO: dict[Site, Hosts] = {
  'global': Hosts(http='https://openapi.okx.com', ws='wss://wspap.okx.com'),
  'eea': Hosts(http='https://eea.okx.com', ws='wss://wseeapap.okx.com'),
  'us': Hosts(http='https://us.okx.com', ws='wss://wsuspap.okx.com'),
  'tr': Hosts(http='https://tr.okx.com', ws='wss://wspap.okx.com'),
}
"""Demo trading shares the HTTP hosts, where a header selects it, and has its own WebSocket
hosts."""
