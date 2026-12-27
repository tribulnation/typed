"""Hosts of Gate's live and test environments."""

from typing_extensions import Mapping
from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class Hosts:
  """Base URLs of one environment."""

  http: str
  sockets: Mapping[str, str]
  """URL of each WebSocket, by the name that endpoints use for it."""


LIVE = Hosts(
  http='https://api.gateio.ws/api/v4',
  sockets={
    'spot': 'wss://api.gateio.ws/ws/v4/',
    'futures/usdt': 'wss://fx-ws.gateio.ws/v4/ws/usdt',
    'futures/btc': 'wss://fx-ws.gateio.ws/v4/ws/btc',
    'futures/usd1': 'wss://fx-ws.gateio.ws/v4/ws/usd1',
    'delivery/usdt': 'wss://fx-ws.gateio.ws/v4/ws/delivery/usdt',
    'delivery/btc': 'wss://fx-ws.gateio.ws/v4/ws/delivery/btc',
    'options': 'wss://op-ws.gateio.live/v4/ws',
    'unified': 'wss://ws.gate.com/v4/ws/unified',
    'cfd': 'wss://fx-ws.gateio.ws/v4/ws/tradfi',
    'stock': 'wss://fx-ws.gateio.ws/v4/ws/stock',
    'announcement': 'wss://api.gateio.ws/ws/v4/ann',
    'crossex/public': 'wss://api.gateio.ws/ws/crossex/public',
    'crossex': 'wss://api.gateio.ws/ws/crossex',
  },
)

TESTNET = Hosts(
  http='https://api-testnet.gateapi.io/api/v4',
  sockets={
    'spot': 'wss://ws-testnet.gate.com/v4/ws/spot',
    'futures/usdt': 'wss://ws-testnet.gate.com/v4/ws/futures/usdt',
    'futures/btc': 'wss://fx-ws-testnet.gateio.ws/v4/ws/btc',
    'delivery/usdt': 'wss://fx-ws-testnet.gateio.ws/v4/ws/delivery/usdt',
    'delivery/btc': 'wss://fx-ws-testnet.gateio.ws/v4/ws/delivery/btc',
    'options': 'wss://ws-testnet.gate.com/v4/ws/options',
  },
)
"""Only part of the products have a testnet."""
