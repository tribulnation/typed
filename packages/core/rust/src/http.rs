//! HTTP that can tell "never sent" from "sent, no answer".

use crate::{Error, Method, Result};
use reqwest::header::{HeaderMap, CONTENT_TYPE};
use std::time::Duration;

#[derive(Clone)]
pub struct Http {
    client: reqwest::Client,
    base: String,
}

pub struct Answer {
    pub status: u16,
    pub body: Vec<u8>,
}

impl Http {
    /// Connects lazily. Never follows a redirect or uses a proxy from the environment.
    pub fn new(base: &str, timeout: Duration) -> Result<Http> {
        let client = reqwest::Client::builder()
            .timeout(timeout)
            .connect_timeout(timeout)
            .redirect(reqwest::redirect::Policy::none())
            .no_proxy()
            .tcp_nodelay(true)
            .build()
            .map_err(|e| Error::NotSent(e.to_string()))?;
        Ok(Http { client, base: base.trim_end_matches('/').to_string() })
    }

    /// Sends once. `target` is the path with its query, sent exactly as given.
    pub async fn send(
        &self,
        method: Method,
        target: &str,
        headers: HeaderMap,
        body: Option<Vec<u8>>,
    ) -> Result<Answer> {
        let url = format!("{}{target}", self.base);
        let mut req = match method {
            Method::Get => self.client.get(url),
            Method::Post => self.client.post(url),
        }
        .headers(headers);
        if let Some(body) = body {
            req = req.header(CONTENT_TYPE, "application/json").body(body);
        }
        let req = req.build().map_err(|e| Error::NotSent(describe(&e)))?;
        let res = self.client.execute(req).await.map_err(|e| {
            // Failing to connect is the only failure that proves nothing was sent.
            if e.is_connect() {
                Error::NotSent(describe(&e))
            } else {
                Error::Lost(describe(&e))
            }
        })?;
        let status = res.status().as_u16();
        let body = res.bytes().await.map_err(|e| Error::Lost(describe(&e)))?;
        Ok(Answer { status, body: body.into() })
    }
}

/// The error and its causes; reqwest's own text stops at "error sending request".
fn describe(e: &reqwest::Error) -> String {
    let mut out = if e.is_timeout() { "timed out: ".to_string() } else { String::new() };
    out.push_str(&e.to_string());
    let mut cause = std::error::Error::source(e);
    while let Some(c) = cause {
        out.push_str(": ");
        out.push_str(&c.to_string());
        cause = c.source();
    }
    out
}
