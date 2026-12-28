"""A fully typed, validated async client for the Backpack API.

Examples:
  ```python
  from typed_backpack import Backpack

  async with Backpack.new(public=True) as client:
    ticker = await client.markets.ticker('SOL_USDC_PERP')
    print(ticker)
  ```
"""

import lazy_loader as lazy

__getattr__, __dir__, __all__ = lazy.attach_stub(__name__, __file__)
