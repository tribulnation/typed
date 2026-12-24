"""A fully typed, validated async client for the BingX API.

Examples:
  ```python
  from typed_bingx import BingX

  async with BingX.new(public=True) as client:
    response = await client.swap.market.book_ticker('BTC-USDT')
    ticker = response['book_ticker']
    print(ticker['bid_price'], ticker['ask_price'])
  ```
"""

import lazy_loader as lazy

__getattr__, __dir__, __all__ = lazy.attach_stub(__name__, __file__)
