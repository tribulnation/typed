# Typed

Async, typed and validated Python clients for crypto exchanges and on-chain data APIs.

[![License: MIT](https://img.shields.io/github/license/tribulnation/typed)](LICENSE)
[![Check](https://github.com/tribulnation/typed/actions/workflows/check.yml/badge.svg)](https://github.com/tribulnation/typed/actions/workflows/check.yml)
[![Python](https://img.shields.io/badge/python-%3E%3D3.10-blue)](https://pypi.org/project/typed-hyperliquid/)

## Why

- **🎯 Precise types.** Request parameters and responses are `TypedDict`s, so your editor and type checker know the shape of every call.
- **✅ Runtime validation.** Responses are validated and parsed at runtime by default: prices the venue sends as strings arrive as `Decimal`. Pass `validate=False` to get the raw JSON values instead.
- **⚡ Async first.** HTTP calls and WebSocket streams.
- **📚 Full surface.** Each exchange client covers the venue's documented endpoints, trading and account ones included. The code is generated from a spec of each venue's API.

## Install

There is one package per venue. Install the ones you need:

```bash
pip install typed-hyperliquid
```

Python 3.10 or newer. The clients share `typed-core`, which is installed with them.

## Quickstart

Fetch the best bid and ask for BTC on Hyperliquid. Public endpoints need no API key.

```python
import asyncio
from typed_hyperliquid import Hyperliquid

async def main():
  async with Hyperliquid.new(public=True) as client:
    book = await client.info.l2_book('BTC')
    bids, asks = book['levels']
    print(bids[0], asks[0])

asyncio.run(main())
```

```
{'n': 5, 'px': Decimal('60027.0'), 'sz': Decimal('0.11931')} {'n': 15, 'px': Decimal('60028.0'), 'sz': Decimal('4.08393')}
```

The exchange clients work the same way: `<Venue>.new(...)`, then `async with`. Pass credentials to `new()` for private endpoints. Each package's docs show how.

## Packages

| | Repo | Status | PyPI |
|--|------|--------|-----|
| <img src="https://catalogue.tribulnation.com/icons/platform/binance.svg" width="20" height="20" /> | [Binance](https://github.com/tribulnation/typed/tree/main/packages/binance) | ✅ Production | [![PyPI](https://img.shields.io/pypi/v/typed-binance)](https://pypi.org/project/typed-binance/) |
| <img src="https://catalogue.tribulnation.com/icons/platform/coinbase.svg" width="20" height="20" /> | [Coinbase](https://github.com/tribulnation/typed/tree/main/packages/coinbase) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-coinbase)](https://pypi.org/project/typed-coinbase/) |
| <img src="https://catalogue.tribulnation.com/icons/platform/okx.svg" width="20" height="20" /> | [OKX](https://github.com/tribulnation/typed/tree/main/packages/okx) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-okx)](https://pypi.org/project/typed-okx/) |
| <img src="https://catalogue.tribulnation.com/icons/platform/bybit.svg" width="20" height="20" /> | [Bybit](https://github.com/tribulnation/typed/tree/main/packages/bybit) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-bybit)](https://pypi.org/project/typed-bybit/) |
| <img src="https://catalogue.tribulnation.com/icons/asset/bitget-token.svg" width="20" height="20" /> | [Bitget](https://github.com/tribulnation/typed/tree/main/packages/bitget) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-bitget)](https://pypi.org/project/typed-bitget/) |
| <img src="https://catalogue.tribulnation.com/icons/asset/hyperliquid.svg" width="20" height="20" /> | [Hyperliquid](https://github.com/tribulnation/typed/tree/main/packages/hyperliquid) | ✅ Production | [![PyPI](https://img.shields.io/pypi/v/typed-hyperliquid)](https://pypi.org/project/typed-hyperliquid/) |
| <img src="https://catalogue.tribulnation.com/icons/platform/mexc.svg" width="20" height="20" /> | [MEXC](https://github.com/tribulnation/typed/tree/main/packages/mexc) | ✅ Production | [![PyPI](https://img.shields.io/pypi/v/typed-mexc)](https://pypi.org/project/typed-mexc/) |
| <img src="https://catalogue.tribulnation.com/icons/platform/kucoin.svg" width="20" height="20" /> | [KuCoin](https://github.com/tribulnation/typed/tree/main/packages/kucoin) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-kucoin)](https://pypi.org/project/typed-kucoin/) |
| <img src="https://catalogue.tribulnation.com/icons/platform/bingx.svg" width="20" height="20" /> | [BingX](https://github.com/tribulnation/typed/tree/main/packages/bingx) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-bingx)](https://pypi.org/project/typed-bingx/) |
| <img src="https://catalogue.tribulnation.com/icons/platform/kraken.svg" width="20" height="20" /> | [Kraken](https://github.com/tribulnation/typed/tree/main/packages/kraken) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-kraken)](https://pypi.org/project/typed-kraken/) |
| <img src="https://catalogue.tribulnation.com/icons/platform/bitstamp.svg" width="20" height="20" /> | [Bitstamp](https://github.com/tribulnation/typed/tree/main/packages/bitstamp) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-bitstamp)](https://pypi.org/project/typed-bitstamp/) |
| <img src="https://catalogue.tribulnation.com/icons/platform/gate.svg" width="20" height="20" /> | [Gate](https://github.com/tribulnation/typed/tree/main/packages/gate) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-gate)](https://pypi.org/project/typed-gate/) |
| <img src="https://catalogue.tribulnation.com/icons/asset/backpack.svg" width="20" height="20" /> | [Backpack](https://github.com/tribulnation/typed/tree/main/packages/backpack) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-backpack)](https://pypi.org/project/typed-backpack/) |
| <img src="https://catalogue.tribulnation.com/icons/platform/ondo-perps.svg" width="20" height="20" /> | [Ondo Perps](https://github.com/tribulnation/typed/tree/main/packages/ondo_perps) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-ondo-perps)](https://pypi.org/project/typed-ondo-perps/) |
| <img src="https://catalogue.tribulnation.com/icons/asset/dydx.svg" width="20" height="20" /> | [dYdX](https://github.com/tribulnation/typed/tree/main/packages/dydx) | ✅ Production | [![PyPI](https://img.shields.io/pypi/v/typed-dydx)](https://pypi.org/project/typed-dydx/) |
| <img src="https://catalogue.tribulnation.com/icons/platform/deribit.svg" width="20" height="20" /> | [Deribit](https://github.com/tribulnation/typed/tree/main/packages/deribit) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-deribit)](https://pypi.org/project/typed-deribit/) |
| <img src="https://catalogue.tribulnation.com/icons/asset/aster.svg" width="20" height="20" /> | [Aster](https://github.com/tribulnation/typed/tree/main/packages/aster) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-aster)](https://pypi.org/project/typed-aster/) |
| <img src="https://catalogue.tribulnation.com/icons/asset/lighter.svg" width="20" height="20" /> | [Lighter](https://github.com/tribulnation/typed/tree/main/packages/lighter) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-lighter)](https://pypi.org/project/typed-lighter/) |
| <img src="https://catalogue.tribulnation.com/icons/asset/grvt.svg" width="20" height="20" /> | [GRVT](https://github.com/tribulnation/typed/tree/main/packages/grvt) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-grvt)](https://pypi.org/project/typed-grvt/) |
| <img src="https://catalogue.tribulnation.com/icons/platform/extended.svg" width="20" height="20" /> | [Extended](https://github.com/tribulnation/typed/tree/main/packages/extended) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-extended)](https://pypi.org/project/typed-extended/) |
| <img src="https://catalogue.tribulnation.com/icons/asset/bit2me.svg" width="20" height="20" /> | [Bit2Me](https://github.com/tribulnation/typed/tree/main/packages/bit2me) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-bit2me)](https://pypi.org/project/typed-bit2me/) |
| <img src="https://catalogue.tribulnation.com/icons/platform/margin-trade.svg" width="20" height="20" /> | [Margin Trade](https://github.com/tribulnation/typed/tree/main/packages/margin_trade) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-margin-trade)](https://pypi.org/project/typed-margin-trade/) |
| <img src="https://catalogue.tribulnation.com/icons/platform/gate.svg" width="20" height="20" /> | [Gate DEX](https://github.com/tribulnation/typed/tree/main/packages/gate_dex) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-gate-dex)](https://pypi.org/project/typed-gate-dex/) |
| <img src="https://catalogue.tribulnation.com/icons/platform/gtrade.svg" width="20" height="20" /> | [gTrade](https://github.com/tribulnation/typed/tree/main/packages/gtrade) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-gtrade)](https://pypi.org/project/typed-gtrade/) |
| <img src="https://catalogue.tribulnation.com/icons/asset/gmx.svg" width="20" height="20" /> | [GMX](https://github.com/tribulnation/typed/tree/main/packages/gmx) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-gmx)](https://pypi.org/project/typed-gmx/) |
| <img src="https://catalogue.tribulnation.com/icons/platform/nado.svg" width="20" height="20" /> | [Nado](https://github.com/tribulnation/typed/tree/main/packages/nado) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-nado)](https://pypi.org/project/typed-nado/) |
| <img src="https://catalogue.tribulnation.com/icons/platform/risex.svg" width="20" height="20" /> | [RISEx](https://github.com/tribulnation/typed/tree/main/packages/risex) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-risex)](https://pypi.org/project/typed-risex/) |
| <img src="https://catalogue.tribulnation.com/icons/asset/edgex.svg" width="20" height="20" /> | [edgeX](https://github.com/tribulnation/typed/tree/main/packages/edgex) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-edgex)](https://pypi.org/project/typed-edgex/) |
| <img src="https://catalogue.tribulnation.com/icons/platform/evedex.svg" width="20" height="20" /> | [EVEDEX](https://github.com/tribulnation/typed/tree/main/packages/evedex) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-evedex)](https://pypi.org/project/typed-evedex/) |
| <img src="https://catalogue.tribulnation.com/icons/platform/pacifica.svg" width="20" height="20" /> | [Pacifica](https://github.com/tribulnation/typed/tree/main/packages/pacifica) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-pacifica)](https://pypi.org/project/typed-pacifica/) |
| <img src="https://catalogue.tribulnation.com/icons/platform/phoenix.svg" width="20" height="20" /> | [Phoenix](https://github.com/tribulnation/typed/tree/main/packages/phoenix) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-phoenix)](https://pypi.org/project/typed-phoenix/) |
| <img src="https://catalogue.tribulnation.com/icons/platform/variational.svg" width="20" height="20" /> | [Variational](https://github.com/tribulnation/typed/tree/main/packages/variational) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-variational)](https://pypi.org/project/typed-variational/) |
| <img src="https://catalogue.tribulnation.com/icons/platform/alchemy.svg" width="20" height="20" /> | [Alchemy](https://github.com/tribulnation/typed/tree/main/packages/alchemy) | ✅ Production | [![PyPI](https://img.shields.io/pypi/v/typed-alchemy)](https://pypi.org/project/typed-alchemy/) |
| <img src="https://catalogue.tribulnation.com/icons/platform/moralis.svg" width="20" height="20" /> | [Moralis](https://github.com/tribulnation/typed/tree/main/packages/moralis) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-moralis)](https://pypi.org/project/typed-moralis/) |
| <img src="https://catalogue.tribulnation.com/icons/platform/etherscan.svg" width="20" height="20" /> | [Etherscan](https://github.com/tribulnation/typed/tree/main/packages/etherscan) | 🧪 Beta | [![PyPI](https://img.shields.io/pypi/v/typed-etherscan)](https://pypi.org/project/typed-etherscan/) |

Documentation for every client: [tribulnation.com/typed](https://tribulnation.com/typed).

## Status

Production packages are used in live trading. Beta packages work but their API may still change. Each package is versioned and released on its own, tagged `<package>-vX.Y.Z`.

## Contributing

The code is generated from a spec kept outside this repo, so a PR here would be overwritten. Please [open an issue](https://github.com/tribulnation/typed/issues) instead; see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT, see [LICENSE](LICENSE).
