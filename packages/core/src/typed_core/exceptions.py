class Error(Exception):
  """Base exception"""
  def __str__(self):
    args = list(map(str, self.args))
    args = self.args[0] if len(self.args) == 1 else ', '.join(map(str, self.args))
    return f'{self.__class__.__name__}({args})'

class NetworkError(Error):
  """Error reaching the server."""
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
