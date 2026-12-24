"""A fully typed, validated async client for the edgeX API.

Examples:
  ```python
  from typed_edgex import EdgeX

  async with EdgeX.new(public=True) as client:
    [btc] = await client.quote.ticker('30000001')
    print(btc['lastPrice'])
  ```
"""

import lazy_loader as lazy

__getattr__, __dir__, __all__ = lazy.attach_stub(__name__, __file__)
