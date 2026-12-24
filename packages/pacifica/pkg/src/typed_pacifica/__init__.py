"""A fully typed, validated async client for the Pacifica API.

Examples:
  ```python
  from typed_pacifica import Pacifica

  async with Pacifica.new(public=True) as client:
    book = await client.markets.orderbook('BTC')
  ```
"""
import lazy_loader as lazy
__getattr__, __dir__, __all__ = lazy.attach_stub(__name__, __file__)
