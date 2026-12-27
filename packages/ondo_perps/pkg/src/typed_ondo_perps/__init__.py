"""A fully typed, validated async client for the Ondo Perps API.

Examples:
  ```python
  from typed_ondo_perps import OndoPerps

  async with OndoPerps.new(public=True) as client:
    trades = await client.market_data.trades(market='XAU-USD.P')
  ```
"""

import lazy_loader as lazy

__getattr__, __dir__, __all__ = lazy.attach_stub(__name__, __file__)
