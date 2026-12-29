//! Bitget's WebSocket messages: v3 (Unified), and v2 (Classic), which names two fields
//! differently.

use crate::auth::{now_millis, sign, Credentials};
use serde::Deserialize;
use serde_json::json;
use std::{borrow::Cow, marker::PhantomData};
use typed_core::{
    ws::{Dialect, Frame, Frames},
    Error, Result,
};

/// Which stream: `topic` is resolved (`books5`, not `books{depth}`).
#[derive(Debug, Clone)]
pub struct StreamKey {
    pub topic: String,
    pub inst_type: String,
    pub symbol: Option<String>,
    pub version: Version,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Version {
    Classic,
    Unified,
}

impl StreamKey {
    pub fn key(&self) -> String {
        key(&self.topic, &self.inst_type, self.symbol.as_deref())
    }

    pub fn arg(&self) -> String {
        let (topic, symbol) = match self.version {
            Version::Classic => ("channel", "instId"),
            Version::Unified => ("topic", "symbol"),
        };
        let mut arg = json!({"instType": self.inst_type, topic: self.topic});
        if let Some(value) = &self.symbol {
            arg[symbol] = value.as_str().into();
        }
        arg.to_string()
    }
}

/// Bitget echoes a symbol that was not asked for as `default`.
fn key(topic: &str, inst_type: &str, symbol: Option<&str>) -> String {
    format!("{topic}:{inst_type}:{}", symbol.unwrap_or("default"))
}

/// The messages of one stream, each read as `T`.
pub struct Pushes<T> {
    frames: Frames,
    of: PhantomData<fn() -> T>,
}

impl<T: serde::de::DeserializeOwned> Pushes<T> {
    pub(crate) fn new(frames: Frames) -> Pushes<T> {
        Pushes { frames, of: PhantomData }
    }

    /// The next message, or why there are no more.
    pub async fn next(&mut self) -> Result<T> {
        let frame = self.frames.next().await?;
        serde_json::from_str(&frame).map_err(|e| Error::Unreadable(e.to_string()))
    }
}

/// The parts of a frame that say what it is. Its data is skipped, not read.
#[derive(Deserialize)]
struct Head<'a> {
    #[serde(borrow)]
    action: Option<Cow<'a, str>>,
    #[serde(borrow)]
    event: Option<Cow<'a, str>>,
    #[serde(borrow)]
    arg: Option<Arg<'a>>,
    code: Option<serde_json::Value>,
    msg: Option<String>,
}

#[derive(Deserialize)]
struct Arg<'a> {
    #[serde(borrow, rename = "instType")]
    inst_type: Option<Cow<'a, str>>,
    #[serde(borrow, alias = "channel")]
    topic: Option<Cow<'a, str>>,
    #[serde(borrow, alias = "instId")]
    symbol: Option<Cow<'a, str>>,
}

impl Arg<'_> {
    fn key(&self) -> Option<String> {
        Some(key(self.topic.as_ref()?, self.inst_type.as_ref()?, self.symbol.as_deref()))
    }
}

/// "User not logged in": the login belongs to a connection, so a new one is needed.
const NOT_LOGGED_IN: &str = "30004";
/// "Connection reset imminent. Please reconnect."
const SERVICE_UPGRADE: &str = "30033";

pub(crate) struct Socket {
    pub login: Option<Credentials>,
}

impl Dialect for Socket {
    fn subscribe(&self, arg: &str) -> String {
        format!(r#"{{"op":"subscribe","args":[{arg}]}}"#)
    }

    fn unsubscribe(&self, arg: &str) -> String {
        format!(r#"{{"op":"unsubscribe","args":[{arg}]}}"#)
    }

    fn login(&self) -> Option<String> {
        self.login.as_ref().map(|c| {
            // Seconds here, unlike the milliseconds of an HTTP request.
            let timestamp = (now_millis() / 1000).to_string();
            let sign = sign(&format!("{timestamp}GET/user/verify"), &c.secret_key);
            json!({"op": "login", "args": [{
                "apiKey": c.access_key, "passphrase": c.passphrase, "timestamp": timestamp, "sign": sign
            }]})
            .to_string()
        })
    }

    fn ping(&self) -> String {
        "ping".into()
    }

    fn read(&self, frame: &str) -> Frame {
        if frame == "pong" {
            return Frame::Ignore;
        }
        let Ok(head) = serde_json::from_str::<Head>(frame) else {
            return Frame::Condemned(format!(
                "unreadable frame: {}",
                frame.chars().take(200).collect::<String>()
            ));
        };
        let key = head.arg.as_ref().and_then(Arg::key);
        if head.action.is_some() {
            return key.map_or(Frame::Ignore, Frame::Push);
        }
        let code = match head.code {
            Some(serde_json::Value::String(s)) => s,
            Some(other) => other.to_string(),
            None => String::new(),
        };
        let refused =
            |code: String| Error::Venue { code, message: head.msg.clone().unwrap_or_default() };
        match head.event.as_deref() {
            Some("error") if code == SERVICE_UPGRADE => Frame::Condemned(head.msg.unwrap_or(code)),
            Some("error") => Frame::Ack { key, result: Err(refused(code)) },
            Some("login") if code != "0" => Frame::Ack { key, result: Err(refused(code)) },
            Some(_) => Frame::Ack { key, result: Ok(()) },
            None => Frame::Ignore,
        }
    }

    fn lost_login(&self, error: &Error) -> bool {
        matches!(error, Error::Venue { code, .. } if code == NOT_LOGGED_IN)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn read(frame: &str) -> Frame {
        Socket { login: None }.read(frame)
    }

    #[test]
    fn sorts_frames() {
        let k = StreamKey {
            topic: "books".into(),
            inst_type: "spot".into(),
            symbol: Some("BTCUSDT".into()),
            version: Version::Unified,
        };
        let arg = k.arg();
        let classic = StreamKey { version: Version::Classic, ..k.clone() };
        assert_eq!(classic.arg(), r#"{"channel":"books","instId":"BTCUSDT","instType":"spot"}"#);
        assert!(
            matches!(read(&format!(r#"{{"action":"snapshot","arg":{},"data":[]}}"#, classic.arg())), Frame::Push(x) if x == k.key())
        );
        assert!(
            matches!(read(&format!(r#"{{"action":"update","arg":{arg},"data":[{{"a":[]}}],"ts":1}}"#)), Frame::Push(x) if x == k.key())
        );
        assert!(
            matches!(read(&format!(r#"{{"event":"subscribe","arg":{arg},"connId":"x"}}"#)), Frame::Ack { key: Some(x), result: Ok(()) } if x == k.key())
        );
        assert!(matches!(
            read(r#"{"event":"login","code":"0"}"#),
            Frame::Ack { result: Ok(()), .. }
        ));
        assert!(matches!(read(r#"{"event":"login","code":0}"#), Frame::Ack { result: Ok(()), .. }));
        assert!(
            matches!(read(r#"{"event":"error","code":30001,"msg":"no"}"#), Frame::Ack { result: Err(Error::Venue { code, .. }), .. } if code == "30001")
        );
        assert!(matches!(
            read(r#"{"event":"error","code":30033,"msg":"reset"}"#),
            Frame::Condemned(_)
        ));
        assert!(matches!(read("pong"), Frame::Ignore));
        assert!(matches!(read("<html>"), Frame::Condemned(_)));
    }
}
