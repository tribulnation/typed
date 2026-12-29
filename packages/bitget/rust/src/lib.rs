//! Bitget, typed. `generated` holds the endpoints; the rest is signing and transport.
//! Experimental: see the README.

mod auth;
mod client;
mod envelope;
#[rustfmt::skip]
#[allow(non_snake_case, non_camel_case_types, clippy::all)]
pub mod generated;
mod streams;

pub use auth::Credentials;
pub use client::{Addresses, Client};
pub use envelope::{ACCOUNT_IS_CLASSIC, ACCOUNT_IS_UTA};
pub use streams::{Pushes, StreamKey, Version};

/// The examples in the README, compiled with the tests.
#[cfg(doctest)]
#[doc = include_str!("../README.md")]
struct Readme;
