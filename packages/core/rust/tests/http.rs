//! Whether a failed request may have reached the server.

use std::time::Duration;
use tokio::{
    io::{AsyncReadExt, AsyncWriteExt},
    net::TcpListener,
};
use typed_core::{
    http::{Answer, Http},
    Error, Method, Result,
};

/// Serves one connection: reads the request, then writes `answer` and closes.
async fn ask(answer: &'static str) -> Result<Answer> {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let base = format!("http://{}", listener.local_addr().unwrap());
    tokio::spawn(async move {
        let (mut socket, _) = listener.accept().await.unwrap();
        let _ = socket.read(&mut [0; 4096]).await;
        let _ = socket.write_all(answer.as_bytes()).await;
    });
    get(&base).await
}

async fn get(base: &str) -> Result<Answer> {
    let http = Http::new(base, Duration::from_secs(5)).unwrap();
    http.send(Method::Get, "/orders?id=1", Default::default(), None).await
}

#[tokio::test]
async fn an_http_failure_is_an_answer() {
    let answer = ask("HTTP/1.1 502 Bad Gateway\r\ncontent-length: 3\r\n\r\nbad").await.unwrap();
    assert_eq!((answer.status, answer.body.as_slice()), (502, &b"bad"[..]));
}

#[tokio::test]
async fn no_connection_means_not_sent() {
    let free = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let base = format!("http://{}", free.local_addr().unwrap());
    drop(free);
    assert!(matches!(get(&base).await, Err(Error::NotSent(_))));
}

#[tokio::test]
async fn an_answer_cut_off_is_lost() {
    for cut in ["", "HTTP/1.1 200 OK\r\ncontent-length: 100\r\n\r\n{"] {
        assert!(matches!(ask(cut).await, Err(Error::Lost(_))), "{cut:?}");
    }
}
