//! What the client sends and reads, against a local server.

use futures_util::{SinkExt, StreamExt};
use std::time::Duration;
use tokio::{
    io::{AsyncReadExt, AsyncWriteExt},
    net::TcpListener,
    time::timeout,
};
use tokio_tungstenite::{accept_async, tungstenite::Message};
use typed_bitget::{
    generated::{uta_account_all_fee_rates as fees, uta_streams_fill as fill},
    Addresses, Client, Credentials, StreamKey, Version,
};
use typed_core::{Error, Num};

typed_core::view! { struct Rate of fees::AllSymbolFeeRate { symbol: String, makerFeeRate: Num } }
typed_core::view! { struct Push of fill::FillPush { action: fill::FillPushAction } }

fn addresses(port: u16) -> Addresses {
    let ws = format!("ws://127.0.0.1:{port}");
    Addresses {
        http: format!("http://127.0.0.1:{port}"),
        public_ws: ws.clone(),
        private_ws: ws.clone(),
        classic_ws: ws,
    }
}

fn key() -> Option<Credentials> {
    let text = |s: &str| s.to_string();
    Some(Credentials { access_key: text("key"), secret_key: text("s"), passphrase: text("pass") })
}

/// Asks for the fee rates; gives the request as it arrived, and what was read of `body`.
async fn ask(body: &str) -> (String, typed_core::Result<Vec<Rate>>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let client = Client::new(&addresses(listener.local_addr().unwrap().port()), key()).unwrap();
    let serve = async {
        let (mut socket, _) = listener.accept().await.unwrap();
        let mut request = vec![0; 4096];
        let n = socket.read(&mut request).await.unwrap();
        let head = format!("HTTP/1.1 200 OK\r\ncontent-length: {}\r\n\r\n", body.len());
        socket.write_all((head + body).as_bytes()).await.unwrap();
        String::from_utf8_lossy(&request[..n]).into_owned()
    };
    let request = fees::AllFeeRatesRequest { category: "SPOT".into(), symbol: None };
    tokio::join!(serve, client.view::<fees::UtaAccountAllFeeRates, _>(&request))
}

#[tokio::test]
async fn signs_a_private_request_and_reads_a_view_of_its_answer() {
    let (sent, rates) = ask(
        r#"{"code":"00000","msg":"success","requestTime":1,"data":[{"symbol":"BTCUSDT","makerFeeRate":"0.0010","new":1}]}"#,
    )
    .await;
    assert!(
        sent.starts_with("GET /api/v3/account/all-fee-rate?category=SPOT HTTP/1.1\r\n"),
        "{sent}"
    );
    for header in
        ["access-key: key", "access-sign: ", "access-timestamp: ", "access-passphrase: pass"]
    {
        assert!(sent.contains(header), "{header} is not in {sent}");
    }
    let rates = rates.unwrap();
    assert_eq!(
        (rates[0].symbol.as_str(), rates[0].makerFeeRate.to_string().as_str()),
        ("BTCUSDT", "0.0010")
    );
}

#[tokio::test]
async fn an_error_of_bitget_keeps_its_code() {
    let (_, answer) = ask(r#"{"code":"40084","msg":"Classic account","data":null}"#).await;
    assert!(
        matches!(answer, Err(Error::Venue { code, .. }) if code == typed_bitget::ACCOUNT_IS_CLASSIC)
    );
}

#[tokio::test]
async fn logs_in_before_it_subscribes_to_a_private_channel() {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let client = Client::new(&addresses(listener.local_addr().unwrap().port()), key()).unwrap();
    let serve = async {
        let mut ws = accept_async(listener.accept().await.unwrap().0).await.unwrap();
        let mut seen = Vec::new();
        for answer in [
            r#"{"event":"login","code":0}"#,
            r#"{"event":"subscribe","arg":{"instType":"UTA","topic":"fill"}}"#,
        ] {
            let Some(Ok(Message::Text(text))) = ws.next().await else { panic!("no request") };
            seen.push(text.to_string());
            ws.send(answer.into()).await.unwrap();
        }
        ws.send(
            r#"{"action":"snapshot","arg":{"instType":"UTA","topic":"fill"},"data":[],"ts":1}"#
                .into(),
        )
        .await
        .unwrap();
        (seen, ws)
    };
    let fills = StreamKey {
        topic: "fill".into(),
        inst_type: "UTA".into(),
        symbol: None,
        version: Version::Unified,
    };
    let read = async {
        let mut pushes = client.stream::<fill::UtaStreamsFill, Push>(fills).await.unwrap();
        pushes.next().await.unwrap()
    };
    let ((seen, _ws), push) = timeout(Duration::from_secs(5), async { tokio::join!(serve, read) })
        .await
        .expect("took too long");
    assert!(
        seen[0].contains(r#""op":"login""#) && seen[1].contains(r#""op":"subscribe""#),
        "{seen:?}"
    );
    assert_eq!(push.action.as_str(), "snapshot");
}
