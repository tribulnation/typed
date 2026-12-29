use std::fmt;

pub type Result<T> = std::result::Result<T, Error>;

/// Why a request failed. `NotSent` and `Lost` are separate because an order needs to know.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Error {
    /// The request never left this machine.
    NotSent(String),
    /// It may have reached the venue, but no complete answer came back.
    Lost(String),
    /// The venue answered something we cannot read.
    Unreadable(String),
    /// The venue answered an HTTP failure without an error code of its own.
    Status { status: u16, body: String },
    /// The venue answered with its own error code.
    Venue { code: String, message: String },
}

impl fmt::Display for Error {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Error::NotSent(m) => write!(f, "not sent: {m}"),
            Error::Lost(m) => write!(f, "no answer: {m}"),
            Error::Unreadable(m) => write!(f, "unreadable answer: {m}"),
            Error::Status { status, body } => write!(f, "HTTP {status}: {body}"),
            Error::Venue { code, message } => write!(f, "{code}, {message}"),
        }
    }
}

impl std::error::Error for Error {}
