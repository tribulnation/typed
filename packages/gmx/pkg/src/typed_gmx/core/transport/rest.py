"""HTTP transport of the GMX API and the oracle API."""

from typing_extensions import Any
from dataclasses import dataclass

from typed_core.http import HttpClient

from ..endpoint.rest import Method, RestClient
from ..envelope import json_result


@dataclass(kw_only=True)
class HttpRestClient(RestClient):
  """One host's HTTP client. It never retries, and never tries another host."""

  base_url: str
  http: HttpClient
  validate: bool

  async def __aenter__(self):
    await self.http.__aenter__()
    return self

  async def __aexit__(self, exc_type, exc_value, traceback):
    await self.http.__aexit__(exc_type, exc_value, traceback)

  async def request(
    self,
    method: Method,
    path: str,
    *,
    body: bytes | None = None,
  ) -> Any:
    """Send one request; see `RestClient.request`.

    Raises:
      BadRequest: GMX refused the request.
      RateLimited: Too many requests.
      ApiError: The server failed. After a `submit`, the order may still execute.
      NetworkError: No reply. After a `submit`, the order may still execute.
      ValidationError: The reply is not JSON.
    """
    headers = {'Accept': 'application/json'}
    if body is not None:
      headers['Content-Type'] = 'application/json'
    response = await self.http.request(
      method, self.base_url + path, content=body, headers=headers
    )
    return json_result(response)
