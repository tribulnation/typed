"""A fully typed, validated async client for the Phoenix API.

Examples:
  ```python
  from typed_phoenix import Phoenix

  async with Phoenix.new(public=True) as client:
    book = await client.exchange.orderbook('SOL')
  ```
"""

import lazy_loader as lazy

__getattr__, __dir__, __all__ = lazy.attach_stub(__name__, __file__)
