"""A fully typed, validated async client for the Variational API.

Examples:
  ```python
  from typed_variational import Variational

  async with Variational.new(environment='testnet') as client:
    ticker = await client.ticker.get('BTC-PERP')
  ```
"""

import lazy_loader as lazy

__getattr__, __dir__, __all__ = lazy.attach_stub(__name__, __file__)
