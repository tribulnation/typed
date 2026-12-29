//! One connection, several subscriptions, against a local server.

use futures_util::{SinkExt, StreamExt};
use std::{sync::Arc, time::Duration};
use tokio::{net::TcpListener, sync::mpsc, time::timeout};
use tokio_tungstenite::{accept_async, tungstenite::Message};
use typed_core::{
    ws::{Conn, Dialect, Frame, Timing},
    Error,
};

/// `sub a` is answered `ok a` or `no a`; `a: text` is a message for `a`.
struct Plain;

impl Dialect for Plain {
    fn subscribe(&self, arg: &str) -> String {
        format!("sub {arg}")
    }
    fn unsubscribe(&self, arg: &str) -> String {
        format!("unsub {arg}")
    }
    fn login(&self) -> Option<String> {
        None
    }
    fn ping(&self) -> String {
        "ping".into()
    }
    fn read(&self, frame: &str) -> Frame {
        if let Some(key) = frame.strip_prefix("ok ") {
            Frame::Ack { key: Some(key.into()), result: Ok(()) }
        } else if let Some(key) = frame.strip_prefix("no ") {
            let refused = Error::Venue { code: "1".into(), message: "no such channel".into() };
            Frame::Ack { key: Some(key.into()), result: Err(refused) }
        } else if let Some((key, _)) = frame.split_once(": ") {
            Frame::Push(key.into())
        } else {
            Frame::Ignore
        }
    }
    fn lost_login(&self, _: &Error) -> bool {
        false
    }
}

/// A server that answers each subscription with an ack and one message, and drops the
/// connection when asked for `drop`. Yields its URL and what it was sent.
async fn server() -> (String, mpsc::UnboundedReceiver<String>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let url = format!("ws://{}", listener.local_addr().unwrap());
    let (log, seen) = mpsc::unbounded_channel();
    tokio::spawn(async move {
        while let Ok((socket, _)) = listener.accept().await {
            let mut ws = accept_async(socket).await.unwrap();
            while let Some(Ok(Message::Text(text))) = ws.next().await {
                let _ = log.send(text.to_string());
                match text.strip_prefix("sub ") {
                    Some("drop") => break,
                    Some("bad") => ws.send("no bad".into()).await.unwrap(),
                    Some(key) => {
                        ws.send(format!("ok {key}").into()).await.unwrap();
                        ws.send(format!("{key}: hello").into()).await.unwrap();
                    }
                    None => {}
                }
            }
        }
    });
    (url, seen)
}

async fn within<T>(work: impl std::future::Future<Output = T>) -> T {
    timeout(Duration::from_secs(5), work).await.expect("took too long")
}

fn connect(url: String) -> Conn {
    Conn::new(url, Arc::new(Plain), Timing::default())
}

#[tokio::test]
async fn each_subscription_gets_its_own_messages() {
    let (url, mut seen) = server().await;
    let conn = connect(url);
    let mut a = within(conn.subscribe("a".into(), "a".into())).await.unwrap();
    let mut b = within(conn.subscribe("b".into(), "b".into())).await.unwrap();
    assert_eq!(within(a.next()).await.unwrap().as_str(), "a: hello");
    assert_eq!(within(b.next()).await.unwrap().as_str(), "b: hello");
    drop(a);
    for expected in ["sub a", "sub b", "unsub a"] {
        assert_eq!(within(seen.recv()).await.unwrap(), expected);
    }
}

#[tokio::test]
async fn a_refusal_leaves_the_others_alone() {
    let (url, _seen) = server().await;
    let conn = connect(url);
    let mut a = within(conn.subscribe("a".into(), "a".into())).await.unwrap();
    let refused = within(conn.subscribe("bad".into(), "bad".into())).await;
    assert!(matches!(refused, Err(Error::Venue { .. })));
    assert_eq!(within(a.next()).await.unwrap().as_str(), "a: hello");
}

#[tokio::test]
async fn a_drop_ends_every_stream_and_the_next_one_reconnects() {
    let (url, _seen) = server().await;
    let conn = connect(url);
    let mut a = within(conn.subscribe("a".into(), "a".into())).await.unwrap();
    within(a.next()).await.unwrap();
    let dropped = within(conn.subscribe("drop".into(), "drop".into())).await;
    assert!(matches!(dropped, Err(Error::Lost(_))));
    assert!(matches!(within(a.next()).await, Err(Error::Lost(_))));
    let mut again = within(conn.subscribe("a".into(), "a".into())).await.unwrap();
    assert_eq!(within(again.next()).await.unwrap().as_str(), "a: hello");
}
