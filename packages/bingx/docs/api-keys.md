# API Keys Setup

Market data and announcements need no key: use `BingX.new(public=True)`. The rest needs an API key
and its secret, which you create on BingX's website.

- Enable only the permissions that you need. BingX has separate ones for reading, spot trading,
  perpetual trading, transfers and withdrawals.
- Restrict the key to your IP addresses if you can.

## Environment Variables

```bash
export BINGX_API_KEY="your_api_key"
export BINGX_API_SECRET="your_api_secret"
```

`BingX.new()` reads them:

```python
from typed_bingx import BingX

async with BingX.new() as client:
  key = await client.account.api_permissions()
  print(key['permissions'], key['ipAddresses'])
```

## Direct Usage

```python
from typed_bingx import BingX

async with BingX.new(
  api_key='your_api_key',
  api_secret='your_api_secret',
) as client:
  ...
```

## Demo Trading

`BingX.new(demo=True)` trades with VST, a virtual coin. It uses the same API key as live trading, so
**only `demo=True` keeps an order off your real account**. The default is live.

```python
from typed_bingx import BingX

async with BingX.new(demo=True) as client:
  for balance in await client.swap.account.balance(currency='VST'):
    print(balance['asset'], balance['availableMargin'])
```

BingX only has demo trading for USDT-M perpetuals (`client.swap`). With `demo=True`, a private
call to any other section raises `AuthError` and sends nothing, so it cannot touch your real
account. The one exception is `client.listen_key`, which demo trading has too. Public data of the other sections comes from the live market.

`client.swap.trade.apply_vst` adds VST to the demo account.

## Troubleshooting

If a signed request fails:

- `AuthError`: check the key, its secret, its permissions and its allowed IP addresses.
- `BadRequest` with code `100421`, `109400` (USDT-M) or `104414` (Coin-M): your computer's clock may be
  wrong. BingX rejects a request that is more than 5 seconds off.

See [Error Handling](reference/error-handling.md) for the rest.
