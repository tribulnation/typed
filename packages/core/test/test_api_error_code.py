"""`ApiError.code` carries the venue's own error code."""

import pickle

import pytest
from grpclib.const import Status
from grpclib.exceptions import GRPCError

from typed_core.exceptions import ApiError, AuthError, BadRequest, NetworkError, RateLimited
from typed_core.grpc import grpc_error


@pytest.mark.parametrize('error_type', [ApiError, BadRequest, AuthError, RateLimited])
def test_code_is_kept_as_sent(error_type: type[ApiError]):
  """Integer and string codes are kept unchanged; the message is unchanged too."""
  assert error_type('Insufficient balance', code=-2010).code == -2010
  error = error_type({'code': 'INSUFFICIENT_BALANCE'}, code='INSUFFICIENT_BALANCE')
  assert error.code == 'INSUFFICIENT_BALANCE'
  assert error.args == ({'code': 'INSUFFICIENT_BALANCE'},)


def test_code_defaults_to_none_and_survives_pickling():
  """An error raised without a code says so, and the code survives a round trip."""
  assert ApiError('boom').code is None
  error = pickle.loads(pickle.dumps(BadRequest('boom', code=1001)))
  assert error.code == 1001
  assert error.args == ('boom',)


@pytest.mark.parametrize(
  'status, error_type',
  [
    (Status.NOT_FOUND, BadRequest),
    (Status.INVALID_ARGUMENT, BadRequest),
    (Status.PERMISSION_DENIED, AuthError),
    (Status.INTERNAL, ApiError),
  ],
)
def test_grpc_status_is_the_code(status: Status, error_type: type[ApiError]):
  """A gRPC API error carries its status name, so NOT_FOUND is not just a BadRequest."""
  error = grpc_error(GRPCError(status, 'details'))
  assert type(error) is error_type
  assert isinstance(error, ApiError)
  assert error.code == status.name


def test_grpc_transport_status_stays_a_network_error():
  """UNAVAILABLE is not an API error and carries no code."""
  error = grpc_error(GRPCError(Status.UNAVAILABLE, 'down'))
  assert type(error) is NetworkError
