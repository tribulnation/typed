class Error(Exception):
  """Base exception"""
  def __str__(self):
    args = list(map(str, self.args))
    args = self.args[0] if len(self.args) == 1 else ', '.join(map(str, self.args))
    return f'{self.__class__.__name__}({args})'

class NetworkError(Error):
  """Error reaching the server.

  `sent` says whether the request reached the server, which decides whether it is safe to
  send again:

  - `False`: it was never sent (the connection failed or no pooled connection came free in
    time). Retrying cannot execute it twice.
  - `True`: it was sent in full and the reply was lost or unreadable (a read timeout, a
    dropped connection while reading). It may have been executed.
  - `None`: unknown, for example a failure halfway through writing it, or the server
    closing the connection without a reply. Treat it as possibly executed.

  The underlying transport error is kept as `__cause__`, rebuilt with its type only: its
  original message can repeat a signed URL.
  """
  sent: bool | None
  """Whether the request reached the server: `False` never sent, `True` sent, `None` unknown."""

  def __init__(self, *args, sent: bool | None = None):
    super().__init__(*args)
    self.sent = sent

  def __str__(self):
    return super().__str__()

class ValidationError(Error):
  """Invalid response format."""
  def __str__(self):
    return super().__str__()

class ApiError(Error):
  """Error returned by the API.

  `code` is the venue's own machine-readable error code when its reply carries one (an
  integer such as `-2010`, or a string such as `"INSUFFICIENT_BALANCE"`), exactly as the
  venue sent it; `None` when it sent none. The message keeps the full reply as before.
  """
  code: int | str | None
  """The venue's error code, as sent, or `None`."""

  def __init__(self, *args, code: int | str | None = None):
    super().__init__(*args)
    self.code = code

  def __str__(self):
    return super().__str__()

class BadRequest(ApiError):
  """Bad request: invalid request, invalid input, etc."""
  def __str__(self):
    return super().__str__()

class AuthError(ApiError):
  """Authentication error: invalid API key, invalid API secret, etc."""
  def __str__(self):
    return super().__str__()

class RateLimited(ApiError):
  """Rate limited: the API has reached the rate limit."""
  def __str__(self):
    return super().__str__()

class LogicError(Error):
  """Logic error: invalid assumptions, logic, or other bugs on the SDK side."""
  def __str__(self):
    return super().__str__()
