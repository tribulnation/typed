use crate::{
    auth::{now_millis, prehash, sign, Credentials},
    envelope::unwrap,
    streams::{Pushes, Socket, StreamKey, Version},
};
use reqwest::header::{HeaderMap, HeaderValue};
use std::{sync::Arc, time::Duration};
use typed_core::{
    http::Http,
    ws::{Conn, Timing},
    Channel, Endpoint, Error, Method, Result, ViewOf,
};

/// Where Bitget is.
#[derive(Debug, Clone)]
pub struct Addresses {
    pub http: String,
    pub public_ws: String,
    pub private_ws: String,
    /// The private stream of a Classic account.
    pub classic_ws: String,
}

impl Default for Addresses {
    fn default() -> Addresses {
        Addresses {
            http: "https://api.bitget.com".into(),
            public_ws: "wss://ws.bitget.com/v3/ws/public".into(),
            private_ws: "wss://ws.bitget.com/v3/ws/private".into(),
            classic_ws: "wss://ws.bitget.com/v2/ws/private".into(),
        }
    }
}

impl Addresses {
    /// The addresses that are not on this machine. Only a literal loopback address
    /// counts: a name could resolve anywhere.
    fn remote(&self) -> Vec<&str> {
        [&self.http, &self.public_ws, &self.private_ws, &self.classic_ws]
            .into_iter()
            .map(String::as_str)
            .filter(|a| !is_loopback(a))
            .collect()
    }
}

fn is_loopback(address: &str) -> bool {
    reqwest::Url::parse(address)
        .ok()
        .and_then(|u| {
            let host = u.host_str()?.trim_matches(['[', ']']).to_string();
            host.parse::<std::net::IpAddr>().ok()
        })
        .is_some_and(|ip| ip.is_loopback())
}

pub struct Client {
    http: Http,
    credentials: Option<Credentials>,
    public: Conn,
    private: Conn,
    classic: Conn,
}

const HTTP_TIMEOUT: Duration = Duration::from_secs(5);

impl Client {
    /// Must run inside tokio. Nothing connects yet.
    ///
    /// While it is experimental it refuses credentials unless every address is on this
    /// machine, so it cannot place a real order.
    pub fn new(addresses: &Addresses, credentials: Option<Credentials>) -> Result<Client> {
        if credentials.is_some() {
            let remote = addresses.remote();
            if !remote.is_empty() {
                return Err(Error::NotSent(format!(
                    "this experimental client takes credentials only for a server on this machine, not {}",
                    remote.join(", ")
                )));
            }
        }
        let conn = |url: &str, login: Option<Credentials>| {
            Conn::new(url.to_string(), Arc::new(Socket { login }), Timing::default())
        };
        Ok(Client {
            http: Http::new(&addresses.http, HTTP_TIMEOUT)?,
            public: conn(&addresses.public_ws, None),
            private: conn(&addresses.private_ws, credentials.clone()),
            classic: conn(&addresses.classic_ws, credentials.clone()),
            credentials,
        })
    }

    pub fn has_credentials(&self) -> bool {
        self.credentials.is_some()
    }

    /// The whole response.
    pub async fn call<E: Endpoint>(&self, params: &E::Params) -> Result<E::Response> {
        self.read::<E, E::Response>(params).await
    }

    /// Only the fields of the view `V`.
    pub async fn view<E: Endpoint, V: ViewOf<E::Response> + serde::de::DeserializeOwned>(
        &self,
        params: &E::Params,
    ) -> Result<V> {
        self.read::<E, V>(params).await
    }

    async fn read<E: Endpoint, T: serde::de::DeserializeOwned>(
        &self,
        params: &E::Params,
    ) -> Result<T> {
        let unsent = |e: serde_json::Error| Error::NotSent(e.to_string());
        let (target, body) = match E::METHOD {
            Method::Get => {
                let query = query(serde_json::to_value(params).map_err(unsent)?);
                (
                    if query.is_empty() {
                        E::PATH.to_string()
                    } else {
                        format!("{}?{query}", E::PATH)
                    },
                    None,
                )
            }
            Method::Post => {
                (E::PATH.to_string(), Some(serde_json::to_string(params).map_err(unsent)?))
            }
        };
        let headers = if E::PRIVATE {
            self.signed(E::METHOD, &target, body.as_deref())?
        } else {
            HeaderMap::new()
        };
        let answer =
            self.http.send(E::METHOD, &target, headers, body.map(String::into_bytes)).await?;
        serde_json::from_str(unwrap(&answer)?)
            .map_err(|e| Error::Unreadable(format!("{}: {e}", E::PATH)))
    }

    fn signed(&self, method: Method, target: &str, body: Option<&str>) -> Result<HeaderMap> {
        let c = self.credentials.as_ref().ok_or_else(no_credentials)?;
        let timestamp = now_millis().to_string();
        let method = if method == Method::Get { "GET" } else { "POST" };
        let signature =
            sign(&prehash(&timestamp, method, target, body.unwrap_or("")), &c.secret_key);
        let mut headers = HeaderMap::new();
        for (name, value) in [
            ("ACCESS-KEY", c.access_key.as_str()),
            ("ACCESS-SIGN", &signature),
            ("ACCESS-TIMESTAMP", &timestamp),
            ("ACCESS-PASSPHRASE", &c.passphrase),
        ] {
            let mut value = HeaderValue::from_str(value).map_err(|_| {
                Error::NotSent(format!("{name} has characters a header cannot carry"))
            })?;
            value.set_sensitive(true);
            headers.insert(
                reqwest::header::HeaderName::from_bytes(name.as_bytes()).expect("a constant name"),
                value,
            );
        }
        Ok(headers)
    }

    /// Opens a channel. `V` is its full message type, or a view of it.
    pub async fn stream<C: Channel, V: ViewOf<C::Push> + serde::de::DeserializeOwned>(
        &self,
        key: StreamKey,
    ) -> Result<Pushes<V>> {
        if C::PRIVATE && self.credentials.is_none() {
            return Err(no_credentials());
        }
        let conn = match key.version {
            Version::Classic if !C::PRIVATE => {
                return Err(Error::NotSent("public streams are read from v3 only".into()))
            }
            Version::Classic => &self.classic,
            Version::Unified if C::PRIVATE => &self.private,
            Version::Unified => &self.public,
        };
        Ok(Pushes::new(conn.subscribe(key.key(), key.arg()).await?))
    }
}

/// Python's client raises its own error for this; here it carries Bitget's code for a
/// missing key, which means the same.
fn no_credentials() -> Error {
    Error::Venue {
        code: "40001".into(),
        message: "this account has no credentials: public data only".into(),
    }
}

/// `key=value` pairs in key order, encoded as Python's `urlencode` does.
fn query(params: serde_json::Value) -> String {
    let serde_json::Value::Object(map) = params else { return String::new() };
    let mut out = String::new();
    for (key, value) in map {
        let text = match value {
            serde_json::Value::String(s) => s,
            other => other.to_string(),
        };
        if !out.is_empty() {
            out.push('&');
        }
        out.push_str(&key);
        out.push('=');
        for b in text.bytes() {
            match b {
                b'A'..=b'Z' | b'a'..=b'z' | b'0'..=b'9' | b'_' | b'.' | b'-' | b'~' => {
                    out.push(b as char)
                }
                b' ' => out.push('+'),
                _ => out.push_str(&format!("%{b:02X}")),
            }
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    fn key() -> Option<Credentials> {
        Some(Credentials { access_key: "k".into(), secret_key: "s".into(), passphrase: "p".into() })
    }

    fn local() -> Addresses {
        Addresses {
            http: "http://127.0.0.1:1".into(),
            public_ws: "ws://127.0.0.1:1/public".into(),
            private_ws: "ws://[::1]:1/private".into(),
            classic_ws: "ws://127.0.0.1:1/classic".into(),
        }
    }

    #[tokio::test]
    async fn refuses_credentials_unless_every_address_is_local() {
        assert!(Client::new(&local(), key()).is_ok());
        assert!(Client::new(&Addresses::default(), None).is_ok());
        assert!(Client::new(&Addresses::default(), key()).is_err());
        let real = Addresses::default();
        for one_remote in [
            Addresses { http: real.http.clone(), ..local() },
            Addresses { public_ws: real.public_ws.clone(), ..local() },
            Addresses { private_ws: real.private_ws.clone(), ..local() },
            Addresses { classic_ws: real.classic_ws.clone(), ..local() },
            Addresses { http: "http://127.0.0.1.example.com".into(), ..local() },
            Addresses { http: "http://localhost:1".into(), ..local() },
            Addresses { http: "http://127.0.0.1@example.com/".into(), ..local() },
            Addresses { http: "http://0.0.0.0:1".into(), ..local() },
            Addresses { http: "nonsense".into(), ..local() },
        ] {
            assert!(Client::new(&one_remote, key()).is_err(), "{one_remote:?}");
        }
    }

    #[test]
    fn orders_and_encodes_the_query() {
        let v = serde_json::json!({"symbol": "BTC/USDT x", "category": "SPOT", "limit": 5});
        assert_eq!(query(v), "category=SPOT&limit=5&symbol=BTC%2FUSDT+x");
    }
}
