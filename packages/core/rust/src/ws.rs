//! One WebSocket connection shared by many subscriptions.
//!
//! A task owns the socket. It connects on the first subscription and again after a drop,
//! when somebody next subscribes. A drop ends every stream with an error: a consumer must
//! know that it missed messages. Subscribe requests go out one at a time, because venues
//! answer them without a request ID.

use crate::{Error, Result};
use futures_util::{SinkExt, StreamExt};
use std::{
    collections::{HashMap, VecDeque},
    sync::{
        atomic::{AtomicU64, Ordering},
        Arc, Mutex,
    },
    time::Duration,
};
use tokio::{
    net::TcpStream,
    sync::{mpsc, oneshot},
    time::{sleep, sleep_until, timeout, Instant},
};
use tokio_tungstenite::{
    connect_async_with_config,
    tungstenite::{Message, Utf8Bytes},
    MaybeTlsStream, WebSocketStream,
};

/// How a venue spells its messages.
pub trait Dialect: Send + Sync + 'static {
    /// The frame that subscribes to `arg` (a JSON object), or unsubscribes from it.
    fn subscribe(&self, arg: &str) -> String;
    fn unsubscribe(&self, arg: &str) -> String;
    /// The login frame a connection needs before anything else, if it needs one.
    fn login(&self) -> Option<String>;
    fn ping(&self) -> String;
    /// Sorts an incoming frame.
    fn read(&self, frame: &str) -> Frame;
    /// Whether this refusal means the connection lost its login, so a new one may work.
    fn lost_login(&self, error: &Error) -> bool;
}

pub enum Frame {
    /// A message for the subscription with this key.
    Push(String),
    /// The answer to the last request, naming its subscription if the venue does.
    Ack {
        key: Option<String>,
        result: Result<()>,
    },
    /// The venue says this connection is finished.
    Condemned(String),
    Ignore,
}

#[derive(Clone, Copy)]
pub struct Timing {
    /// To connect, and for each answer.
    pub answer: Duration,
    pub ping: Duration,
    /// Silence, pongs included, after which the connection is dead.
    pub silence: Duration,
    /// Frames a stream may leave unread before it fails.
    pub backlog: usize,
}

impl Default for Timing {
    fn default() -> Timing {
        Timing {
            answer: Duration::from_secs(10),
            ping: Duration::from_secs(30),
            silence: Duration::from_secs(45),
            backlog: 4096,
        }
    }
}

const LOGIN_ATTEMPTS: u32 = 4;
const FIRST_BACKOFF: Duration = Duration::from_millis(250);
const MAX_BACKOFF: Duration = Duration::from_secs(5);

type Socket = WebSocketStream<MaybeTlsStream<TcpStream>>;
type Ended = Arc<Mutex<Option<Error>>>;

enum Command {
    Subscribe(Request),
    Unsubscribe { id: u64, key: String, arg: String },
    Reset,
}

struct Request {
    id: u64,
    key: String,
    arg: String,
    sink: mpsc::Sender<Utf8Bytes>,
    ended: Ended,
    done: oneshot::Sender<Result<()>>,
}

pub struct Conn {
    commands: mpsc::UnboundedSender<Command>,
    dialect: Arc<dyn Dialect>,
    backlog: usize,
    ids: AtomicU64,
}

/// The frames of one subscription. Dropping it unsubscribes.
pub struct Frames {
    frames: mpsc::Receiver<Utf8Bytes>,
    ended: Ended,
    commands: mpsc::UnboundedSender<Command>,
    id: u64,
    key: String,
    arg: String,
}

impl Frames {
    /// The next frame, or why there are no more.
    pub async fn next(&mut self) -> Result<Utf8Bytes> {
        match self.frames.recv().await {
            Some(frame) => Ok(frame),
            None => Err(self
                .ended
                .lock()
                .unwrap()
                .clone()
                .unwrap_or(Error::Lost("the connection closed".into()))),
        }
    }
}

impl Drop for Frames {
    fn drop(&mut self) {
        let _ = self.commands.send(Command::Unsubscribe {
            id: self.id,
            key: std::mem::take(&mut self.key),
            arg: std::mem::take(&mut self.arg),
        });
    }
}

impl Conn {
    /// Starts the owning task. Nothing connects until the first subscription.
    pub fn new(url: String, dialect: Arc<dyn Dialect>, timing: Timing) -> Conn {
        let (commands, inbox) = mpsc::unbounded_channel();
        let actor = Actor { url, dialect: dialect.clone(), timing, commands: inbox };
        tokio::spawn(actor.run());
        Conn { commands, dialect, backlog: timing.backlog, ids: AtomicU64::new(0) }
    }

    /// Subscribes to `arg`, whose messages carry `key`. One subscription per key at a time.
    pub async fn subscribe(&self, key: String, arg: String) -> Result<Frames> {
        let mut attempt = 1;
        loop {
            match self.subscribe_once(key.clone(), arg.clone()).await {
                Err(e) if self.dialect.lost_login(&e) && attempt < LOGIN_ATTEMPTS => {
                    let _ = self.commands.send(Command::Reset);
                    sleep(FIRST_BACKOFF * 2u32.pow(attempt)).await;
                    attempt += 1;
                }
                other => return other,
            }
        }
    }

    async fn subscribe_once(&self, key: String, arg: String) -> Result<Frames> {
        let (sink, frames) = mpsc::channel(self.backlog);
        let (done, answer) = oneshot::channel();
        let ended = Ended::default();
        let id = self.ids.fetch_add(1, Ordering::Relaxed);
        let stopped = || Error::NotSent("the connection task stopped".into());
        // Built first, so a caller that gives up while waiting still unsubscribes.
        let out = Frames {
            frames,
            ended: ended.clone(),
            commands: self.commands.clone(),
            id,
            key: key.clone(),
            arg: arg.clone(),
        };
        self.commands
            .send(Command::Subscribe(Request { id, key, arg, sink, ended, done }))
            .map_err(|_| stopped())?;
        answer.await.map_err(|_| stopped())??;
        Ok(out)
    }
}

struct Actor {
    url: String,
    dialect: Arc<dyn Dialect>,
    timing: Timing,
    commands: mpsc::UnboundedReceiver<Command>,
}

struct Sub {
    id: u64,
    sink: mpsc::Sender<Utf8Bytes>,
    ended: Ended,
}

/// A request waiting to be sent, or for its answer.
enum Op {
    Login,
    Subscribe { id: u64, key: String, arg: String, done: oneshot::Sender<Result<()>> },
    Unsubscribe { key: String, arg: String },
}

impl Op {
    fn key(&self) -> Option<&str> {
        match self {
            Op::Login => None,
            Op::Subscribe { key, .. } | Op::Unsubscribe { key, .. } => Some(key),
        }
    }
}

impl Actor {
    async fn run(mut self) {
        let mut failures = 0u32;
        while let Some(command) = self.commands.recv().await {
            let Command::Subscribe(first) = command else { continue };
            if failures > 0 {
                sleep((FIRST_BACKOFF * 2u32.pow(failures.min(8) - 1)).min(MAX_BACKOFF)).await;
            }
            match self.connect().await {
                Ok(socket) => {
                    let mut session = Session::new(self.dialect.clone(), self.timing, socket);
                    let answered = session.run(first, &mut self.commands).await;
                    failures = if answered { 0 } else { failures + 1 };
                }
                Err(e) => {
                    failures += 1;
                    let _ = first.done.send(Err(e.clone()));
                    // Whoever queued up meanwhile wanted this same connection.
                    while let Ok(command) = self.commands.try_recv() {
                        if let Command::Subscribe(r) = command {
                            let _ = r.done.send(Err(e.clone()));
                        }
                    }
                }
            }
        }
    }

    async fn connect(&self) -> Result<Socket> {
        let failed = |m: String| Error::NotSent(format!("cannot connect to {}: {m}", self.url));
        match timeout(self.timing.answer, connect_async_with_config(&self.url, None, true)).await {
            Ok(Ok((socket, _))) => Ok(socket),
            Ok(Err(e)) => Err(failed(e.to_string())),
            Err(_) => Err(failed("timed out".into())),
        }
    }
}

struct Session {
    dialect: Arc<dyn Dialect>,
    timing: Timing,
    socket: Socket,
    subs: HashMap<String, Sub>,
    queue: VecDeque<Op>,
    waiting: Option<(Op, Instant)>,
    answered: bool,
}

impl Session {
    fn new(dialect: Arc<dyn Dialect>, timing: Timing, socket: Socket) -> Session {
        let queue = dialect.login().map(|_| Op::Login).into_iter().collect();
        Session {
            dialect,
            timing,
            socket,
            subs: HashMap::new(),
            queue,
            waiting: None,
            answered: false,
        }
    }

    /// Serves until the connection ends, then ends everything on it. Whether the venue
    /// answered anything at all.
    async fn run(
        &mut self,
        first: Request,
        commands: &mut mpsc::UnboundedReceiver<Command>,
    ) -> bool {
        self.accept(first);
        let error = self.serve(commands).await;
        let _ = timeout(Duration::from_secs(1), self.socket.close(None)).await;
        for (_, sub) in self.subs.drain() {
            *sub.ended.lock().unwrap() = Some(error.clone());
        }
        for op in self.waiting.take().map(|(op, _)| op).into_iter().chain(self.queue.drain(..)) {
            if let Op::Subscribe { done, .. } = op {
                let _ = done.send(Err(error.clone()));
            }
        }
        self.answered
    }

    async fn serve(&mut self, commands: &mut mpsc::UnboundedReceiver<Command>) -> Error {
        let mut ping = Instant::now() + self.timing.ping;
        let mut heard = Instant::now();
        loop {
            if self.waiting.is_none() {
                if let Some(op) = self.queue.pop_front() {
                    let frame = match &op {
                        Op::Login => self.dialect.login().unwrap_or_default(),
                        Op::Subscribe { arg, .. } => self.dialect.subscribe(arg),
                        Op::Unsubscribe { arg, .. } => self.dialect.unsubscribe(arg),
                    };
                    self.waiting = Some((op, Instant::now() + self.timing.answer));
                    if let Err(e) = self.send(frame).await {
                        return e;
                    }
                }
            }
            let answer_by = self.waiting.as_ref().map_or(ping, |(_, by)| *by);
            tokio::select! {
                frame = self.socket.next() => {
                    heard = Instant::now();
                    match frame {
                        Some(Ok(Message::Text(text))) => if let Err(e) = self.receive(text) { return e },
                        Some(Ok(Message::Close(why))) => return Error::Lost(format!("the venue closed the connection: {why:?}")),
                        Some(Ok(_)) => {}
                        Some(Err(e)) => return Error::Lost(e.to_string()),
                        None => return Error::Lost("the connection ended".into()),
                    }
                }
                command = commands.recv() => match command {
                    Some(Command::Subscribe(request)) => self.accept(request),
                    Some(Command::Unsubscribe { id, key, arg }) => self.unsubscribe(id, key, arg),
                    Some(Command::Reset) => return Error::Lost("reconnecting to log in again".into()),
                    None => return Error::Lost("the client closed".into()),
                },
                _ = sleep_until(answer_by), if self.waiting.is_some() => {
                    if let Some((op, _)) = self.waiting.take() {
                        let error = Error::Lost(format!("no answer within {:?}", self.timing.answer));
                        match op {
                            Op::Login => return error,
                            op => self.finish(op, Err(error)),
                        }
                    }
                }
                _ = sleep_until(ping) => {
                    ping += self.timing.ping;
                    let frame = self.dialect.ping();
                    if let Err(e) = self.send(frame).await { return e }
                }
                _ = sleep_until(heard + self.timing.silence) => {
                    return Error::Lost(format!("nothing heard for {:?}", self.timing.silence));
                }
            }
        }
    }

    async fn send(&mut self, frame: String) -> Result<()> {
        match timeout(self.timing.answer, self.socket.send(Message::Text(frame.into()))).await {
            Ok(Ok(())) => Ok(()),
            Ok(Err(e)) => Err(Error::Lost(e.to_string())),
            Err(_) => Err(Error::Lost("the connection stopped taking messages".into())),
        }
    }

    fn accept(&mut self, r: Request) {
        if self.subs.contains_key(&r.key) {
            let _ = r.done.send(Err(Error::NotSent(format!("already subscribed to {}", r.key))));
        } else {
            // Registered before the answer: the first message may come right behind it.
            self.subs.insert(r.key.clone(), Sub { id: r.id, sink: r.sink, ended: r.ended });
            self.queue.push_back(Op::Subscribe { id: r.id, key: r.key, arg: r.arg, done: r.done });
        }
    }

    fn unsubscribe(&mut self, id: u64, key: String, arg: String) {
        if self.subs.get(&key).is_some_and(|s| s.id == id) {
            self.subs.remove(&key);
            // Not sent yet: nothing to undo at the venue.
            let before = self.queue.len();
            self.queue.retain(|op| !matches!(op, Op::Subscribe { id: other, .. } if *other == id));
            if self.queue.len() == before {
                self.queue.push_back(Op::Unsubscribe { key, arg });
            }
        }
    }

    fn receive(&mut self, text: Utf8Bytes) -> Result<()> {
        match self.dialect.read(&text) {
            Frame::Push(key) => {
                let failed = match self.subs.get(&key) {
                    Some(sub) => match sub.sink.try_send(text) {
                        Ok(()) => false,
                        Err(_) => {
                            *sub.ended.lock().unwrap() = Some(Error::Lost(
                                "messages arrived faster than they were read".into(),
                            ));
                            true
                        }
                    },
                    None => false,
                };
                // Closing the sink ends the stream; its owner then unsubscribes.
                if failed {
                    if let Some(sub) = self.subs.get_mut(&key) {
                        sub.sink = mpsc::channel(1).0;
                    }
                }
            }
            Frame::Ack { key, result } => {
                self.answered |= result.is_ok();
                let ours = match (&self.waiting, &key) {
                    (Some((op, _)), Some(key)) => op.key().is_none_or(|k| k == key),
                    (Some(_), None) => true,
                    (None, _) => false,
                };
                if ours {
                    if let Some((op, _)) = self.waiting.take() {
                        match (op, result) {
                            (Op::Login, Err(e)) => return Err(e),
                            (op, result) => self.finish(op, result),
                        }
                    }
                } else if let Err(e) = result {
                    if self.dialect.lost_login(&e) {
                        return Err(Error::Lost(e.to_string()));
                    }
                }
            }
            Frame::Condemned(why) => return Err(Error::Lost(why)),
            Frame::Ignore => {}
        }
        Ok(())
    }

    fn finish(&mut self, op: Op, result: Result<()>) {
        if let Op::Subscribe { id, key, done, .. } = op {
            if result.is_err() && self.subs.get(&key).is_some_and(|s| s.id == id) {
                self.subs.remove(&key);
            }
            let _ = done.send(result);
        }
    }
}
