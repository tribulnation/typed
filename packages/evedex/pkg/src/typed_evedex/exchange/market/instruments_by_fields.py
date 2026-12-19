"""`instruments`, with the record shape picked by `fields` instead of by validation."""

from typing_extensions import Literal, overload

from typed_evedex.schemas import Instrument

from .instruments import (
  InstrumentInfo,
  Instruments,
  InstrumentSummary,
  Request,
  Response,
)

RESPONSES: dict[Literal['short', 'metrics'] | None, type] = {
  None: list[InstrumentInfo],
  'short': list[InstrumentSummary],
  'metrics': list[Instrument],
}
"""Response type for each `fields` value.

Validating against the union of the three shapes lets pydantic pick whichever member fits
best, so a full record that misses one field's declared type (a new enum value in one row
is enough) silently comes back as the 12-key `short` summary, every row trimmed.
"""


class InstrumentsByFields(Instruments):
  """`instruments`, returning and validating the shape that `fields` asks for."""

  @overload
  async def instruments(
    self,
    fields: None = None,
    *,
    instrument: str | None = None,
    limit: int | None = None,
    offset: int | None = None,
    validate: bool | None = None,
  ) -> list[InstrumentInfo]: ...

  @overload
  async def instruments(
    self,
    fields: Literal['short'],
    *,
    instrument: str | None = None,
    limit: int | None = None,
    offset: int | None = None,
    validate: bool | None = None,
  ) -> list[InstrumentSummary]: ...

  @overload
  async def instruments(
    self,
    fields: Literal['metrics'],
    *,
    instrument: str | None = None,
    limit: int | None = None,
    offset: int | None = None,
    validate: bool | None = None,
  ) -> list[Instrument]: ...

  async def instruments(
    self,
    fields: Literal['short', 'metrics'] | None = None,
    *,
    instrument: str | None = None,
    limit: int | None = None,
    offset: int | None = None,
    validate: bool | None = None,
  ) -> Response:
    """Return every instrument registered on the exchange, including ones not open for trading. The record shape depends on `fields`: full records by default, `short` for a light summary with the funding rate, `metrics` for full records plus funding, volume and open interest (documented upstream as heavy; avoid calling it often). An instrument whose `trading` is `none` or `restricted` accepts no orders; `onlyClose` allows only closing positions and cancelling orders. Public.

    The response is validated against the shape `fields` selects, so a record that does
    not match it raises rather than coming back as another shape.

    Args:
      fields: Record shape: omit for full records, `short` for summaries, `metrics` for full records with market metrics.
      instrument: Instrument symbol filter, e.g. `ETHUSD`. Ignored by the venue as observed: every instrument is returned.
      limit: Maximum number of instruments to return.
      offset: Number of instruments to skip.
      validate: Override this call's response validation; falls back to the client-level default when omitted.

    References:
      - [Official docs](https://docs.evedex.com/developers/developers/public_exchange_data)
    """
    request: Request = Request()
    if fields is not None:
      request['fields'] = fields
    if instrument is not None:
      request['instrument'] = instrument
    if limit is not None:
      request['limit'] = limit
    if offset is not None:
      request['offset'] = offset
    return await self.request(
      request,
      method='GET',
      path='/api/market/instrument',
      meta={},
      validate=validate,
      request_type=Request,
      response_type=RESPONSES[fields],
    )
