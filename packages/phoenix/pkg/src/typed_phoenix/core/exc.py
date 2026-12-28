"""The exceptions every call raises."""

from typed_core.exceptions import (
  ApiError,
  AuthError,
  BadRequest,
  Error,
  LogicError,
  NetworkError,
  RateLimited,
  ValidationError,
)

__all__ = [
  'ApiError',
  'AuthError',
  'BadRequest',
  'Error',
  'LogicError',
  'NetworkError',
  'RateLimited',
  'ValidationError',
]
