# Typed Core for Rust

> **Experimental.** The API changes without notice, and the crate is not on crates.io.

What a typed exchange client in Rust needs whatever the exchange. It is the Rust counterpart of
[`typed-core`](../README.md) for Python, and much smaller: it has no client of its own yet.

| Item | What it does |
| --- | --- |
| `Num` | A decimal read from the message text, digit for digit. A number that does not fit is an error, never rounded, and never passes through a float. |
| `Int`, `Millis`, `Blank`, `wire_enum!` | Other values as exchanges send them. An enum keeps a value it does not know as `Other`. |
| `Endpoint`, `Channel` | One HTTP request or WebSocket channel, with its full types. |
| `view!` | A struct that reads only some fields of a full type, checked when compiling. |
| `Detailed` | A value together with the exchange's own JSON. |
| `http` | HTTP that tells a request that was never sent from one whose answer was lost. |
| `ws` | One WebSocket connection shared by many subscriptions. A drop ends every stream with an error, so nobody misses messages unknowingly. |

## Reading only what you use

```rust
#[derive(serde::Deserialize)]
pub struct Order {
    pub id: String,
    pub price: typed_core::Num,
    pub note: String,
}

typed_core::view! { struct Brief of Order { id: String, price: typed_core::Num } }

let brief: Brief = serde_json::from_str(r#"{"id": "7", "price": "0.10"}"#).unwrap();
assert_eq!(brief.price.to_string(), "0.10");
```

`Brief` does not compile if `Order` has no such field, or has it with another type.

## Development

From the root of the repository, with the Rust version in `rust-toolchain.toml`:

```bash
cargo test --workspace
```
