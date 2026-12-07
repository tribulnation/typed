"""Host overrides: dedicated hostnames (e.g. a colocation setup) KuCoin assigns an account in place of the public ones, per connection."""

from collections.abc import Mapping
from urllib.parse import urlsplit, urlunsplit
import os

from typing_extensions import Literal, get_args

Connection = Literal[
  'rest',
  'futures_rest',
  'broker_rest',
  'spot_ws',
  'futures_ws',
  'uta_private_ws',
  'trade_ws',
  'uta_trade_ws',
]
"""A connection whose host can be overridden: the three REST base URLs, the Classic
Spot/Margin and Futures WebSockets (whose bullet-token endpoint is then replaced), the
UTA private push, and Classic and UTA order entry. Classic and UTA order entry share the
public host `wsapi.kucoin.com` but may get distinct dedicated ones, hence per connection
rather than per public host."""

CONNECTIONS: tuple[Connection, ...] = get_args(Connection)

Hosts = Mapping[Connection, str]
"""Hostname (no scheme, no path) per overridden connection; the rest keep their default."""

HOSTS_ENV = 'KUCOIN_HOSTS'


def parse_hosts(value: str) -> dict[Connection, str]:
  """Parse `KUCOIN_HOSTS`: comma-separated `connection=hostname` pairs.

  Raises:
    ValueError: A pair is malformed or names an unknown connection.
  """
  out: dict[Connection, str] = {}
  for pair in value.split(','):
    if pair.strip():
      name, sep, host = pair.partition('=')
      name, host = name.strip(), host.strip()
      if not sep or not host or '/' in host:
        raise ValueError(
          f'{HOSTS_ENV}: expected connection=hostname, got {pair.strip()!r}'
        )
      if name not in CONNECTIONS:
        raise ValueError(
          f'{HOSTS_ENV}: unknown connection {name!r}, expected one of {", ".join(CONNECTIONS)}'
        )
      out[name] = host
  return out


def resolve_hosts(hosts: Hosts | None) -> Hosts:
  """The host overrides a client uses: `hosts` when given, else `KUCOIN_HOSTS` (none when unset)."""
  if hosts is not None:
    unknown = set(hosts) - set(CONNECTIONS)
    if unknown:
      raise ValueError(
        f'unknown host override connection(s): {", ".join(sorted(unknown))}'
      )
    return dict(hosts)
  else:
    return parse_hosts(os.environ.get(HOSTS_ENV, ''))


def routed(url: str, host: str | None) -> str:
  """`url` with its hostname replaced by `host`, keeping scheme, path and query; unchanged without `host`."""
  if host is None:
    return url
  else:
    parts = urlsplit(url)
    return urlunsplit(parts._replace(netloc=host))
