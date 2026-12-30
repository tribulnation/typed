# Typed Bitget for Rust

> **Experimental.** The API changes without notice, and the crate is not on crates.io. It takes
> credentials only for a server on this machine, so it cannot trade on Bitget yet.

Part of Bitget's API with the types of its documentation: 36 endpoints, against all of them in the
[Python client](../README.md). They cover market data, orders, fills, balances, positions and fees
on spot, margin and futures, for Unified and Classic accounts, and three WebSocket channels.

```rust,no_run
use typed_bitget::{generated::classic_mix_market_symbol_price as price, Addresses, Client};

#[tokio::main(flavor = "current_thread")]
async fn main() -> typed_core::Result<()> {
    let client = Client::new(&Addresses::default(), None)?;
    let request = price::SymbolPriceRequest {
        productType: "USDT-FUTURES".into(),
        symbol: "BTCUSDT".into(),
    };
    for row in client.call::<price::ClassicMixMarketSymbolPrice>(&request).await? {
        println!("{} {}", row.symbol, row.indexPrice);
    }
    Ok(())
}
```

1. **Numbers keep every digit.** They are `typed_core::Num`, a decimal, and never pass through a
   float.
2. **Names are Bitget's.** `productType` is `productType`, so its documentation applies as it is.
3. **`call` reads the whole answer, `view` only the fields you declare** with
   [`typed_core::view!`](../../core/rust/README.md). A change in a field you do not use then
   breaks nothing.
4. **A failure says whether the request may have arrived:** `NotSent`, or `Lost`. An order needs
   to know.
5. **`stream` shares one connection** between all its channels. When it drops, every stream ends
   with an error.

`src/generated` is written by a generator. Please report a wrong type as an issue.
