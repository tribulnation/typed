use base64::{engine::general_purpose::STANDARD, Engine};
use hmac::{Hmac, Mac};
use sha2::Sha256;
use std::{
    fmt,
    time::{SystemTime, UNIX_EPOCH},
};

/// Bitget's three-part API key. Printing it shows no secret.
#[derive(Clone)]
pub struct Credentials {
    pub access_key: String,
    pub secret_key: String,
    pub passphrase: String,
}

impl fmt::Debug for Credentials {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("Credentials(hidden)")
    }
}

pub fn now_millis() -> u128 {
    SystemTime::now().duration_since(UNIX_EPOCH).map_or(0, |d| d.as_millis())
}

pub fn sign(message: &str, secret: &str) -> String {
    let mut mac =
        Hmac::<Sha256>::new_from_slice(secret.as_bytes()).expect("HMAC takes a key of any length");
    mac.update(message.as_bytes());
    STANDARD.encode(mac.finalize().into_bytes())
}

/// What a private request signs: exactly the text that is sent.
pub fn prehash(timestamp: &str, method: &str, target: &str, body: &str) -> String {
    format!("{timestamp}{method}{target}{body}")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn signs_like_the_python_client() {
        // From typed_bitget.core.auth with the same made-up key.
        let text = prehash(
            "1700000000000",
            "POST",
            "/api/v3/trade/place-order",
            r#"{"symbol":"BTCUSDT"}"#,
        );
        assert_eq!(sign(&text, "test-secret"), "LqlFt9uj0jLxCss5VvxXpg4Wp1w2lgP/ULb37PpwL8Y=");
    }

    #[test]
    fn hides_secrets_when_printed() {
        let c = Credentials {
            access_key: "aaa".into(),
            secret_key: "bbb".into(),
            passphrase: "ccc".into(),
        };
        assert_eq!(format!("{c:?}"), "Credentials(hidden)");
    }
}
