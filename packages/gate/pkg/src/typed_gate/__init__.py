"""A fully typed, validated async client for the Gate API.

Examples:
  ```python
  from typed_gate import Gate

  async with Gate.new(public=True) as client:
    tickers = await client.spot.tickers(currency_pair='BTC_USDT')
    print(tickers[0]['last'])
  ```
"""

import lazy_loader as lazy

__getattr__, __dir__, __all__ = lazy.attach_stub(__name__, __file__)
