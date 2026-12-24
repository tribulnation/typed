"""The hosts of live and demo trading."""

from typing_extensions import Mapping
from dataclasses import dataclass

from .endpoint.stream import Product


@dataclass(frozen=True, kw_only=True)
class Hosts:
  """Where each part of the API is served."""

  http: str
  """Everything over HTTP but USDT-M perpetuals and listen keys."""
  swap_http: str
  """USDT-M perpetuals and listen keys, the calls that demo trading has."""
  ws: Mapping[Product, str]


LIVE = Hosts(
  http='https://open-api.bingx.com',
  swap_http='https://open-api.bingx.com',
  ws={
    'swap': 'wss://open-api-swap.bingx.com/swap-market',
    'cswap': 'wss://open-api-cswap-ws.bingx.com/market',
    'spot': 'wss://open-api-ws.bingx.com/market',
  },
)
DEMO = Hosts(
  http=LIVE.http,
  swap_http='https://open-api-vst.bingx.com',
  ws={**LIVE.ws, 'swap': 'wss://vst-open-api-ws.bingx.com/swap-market'},
)
"""Only USDT-M perpetuals have demo trading. The rest is live, for public data only."""
