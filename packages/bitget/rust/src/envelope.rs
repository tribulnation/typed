use serde::Deserialize;
use serde_json::value::RawValue;
use typed_core::{http::Answer, Error, Result};

/// A Unified endpoint was called on a Classic account.
pub const ACCOUNT_IS_CLASSIC: &str = "40084";
/// A Classic endpoint was called on a Unified account.
pub const ACCOUNT_IS_UTA: &str = "40085";

#[derive(Deserialize)]
struct Envelope<'a> {
    code: String,
    #[serde(default)]
    msg: Option<String>,
    #[serde(borrow, default)]
    data: Option<&'a RawValue>,
}

/// The `data` of an answer, or the error it carries. Bitget reports most errors with
/// HTTP 200 and some with 4xx, so its own code is looked at first.
pub fn unwrap(answer: &Answer) -> Result<&str> {
    let ok = (200..300).contains(&answer.status);
    match serde_json::from_slice::<Envelope>(&answer.body) {
        Ok(e) if e.code != "00000" => {
            Err(Error::Venue { code: e.code, message: e.msg.unwrap_or_default() })
        }
        Ok(e) if ok => Ok(e.data.map_or("null", RawValue::get)),
        Err(e) if ok => Err(Error::Unreadable(e.to_string())),
        _ => Err(Error::Status {
            status: answer.status,
            body: String::from_utf8_lossy(&answer.body).chars().take(300).collect(),
        }),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn read(status: u16, body: &str) -> Result<String> {
        unwrap(&Answer { status, body: body.into() }).map(String::from)
    }

    #[test]
    fn reads_success_and_every_failure() {
        assert_eq!(
            read(200, r#"{"code":"00000","msg":"success","requestTime":1,"data":[1.50]}"#),
            Ok("[1.50]".into())
        );
        assert_eq!(read(200, r#"{"code":"00000"}"#), Ok("null".into()));
        let mode = Err(Error::Venue { code: "40084".into(), message: "classic".into() });
        assert_eq!(read(400, r#"{"code":"40084","msg":"classic"}"#), mode);
        assert_eq!(read(200, r#"{"code":"40084","msg":"classic"}"#), mode);
        assert!(matches!(read(502, "<html>"), Err(Error::Status { status: 502, .. })));
        assert!(matches!(read(500, r#"{"code":"00000"}"#), Err(Error::Status { status: 500, .. })));
        assert!(matches!(read(200, "<html>"), Err(Error::Unreadable(_))));
    }
}
