"""A fully typed, validated async client for the GMX API.

Examples:
  ```python
  from typed_gmx import GMX

  async with GMX.new(public=True) as client:
    markets = await client.api.markets.tickers()
    print(markets[0]['symbol'], markets[0]['markPrice'])
  ```
"""

import lazy_loader as lazy

__getattr__, __dir__, __all__ = lazy.attach_stub(__name__, __file__)
