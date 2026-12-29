//! What every typed venue client shares: exact numbers, endpoints, views, HTTP, WebSocket.

mod error;
pub mod http;
mod num;
mod view;
mod wire;
pub mod ws;

pub use error::{Error, Result};
pub use num::Num;
pub use rust_decimal::Decimal;
#[doc(hidden)]
pub use serde;
pub use view::{Detailed, ViewOf};
pub use wire::{Blank, Int, Millis};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Method {
    Get,
    Post,
}

/// One HTTP request a venue answers, with its full response type.
pub trait Endpoint {
    const METHOD: Method;
    const PATH: &'static str;
    /// Whether it needs a signature.
    const PRIVATE: bool;
    type Params: serde::Serialize;
    type Response: serde::de::DeserializeOwned;
}

/// One WebSocket channel, with the full type of its messages.
pub trait Channel {
    const TOPIC: &'static str;
    const PRIVATE: bool;
    type Params: serde::Serialize;
    type Push: serde::de::DeserializeOwned;
}

/// Whether `json` reads as `T`, for the tests of generated types.
#[doc(hidden)]
pub fn reads<T: serde::de::DeserializeOwned>(json: &str) -> std::result::Result<(), String> {
    serde_json::from_str::<T>(json).map(drop).map_err(|e| e.to_string())
}

/// The examples in the README, compiled and run with the tests.
#[cfg(doctest)]
#[doc = include_str!("../README.md")]
struct Readme;
