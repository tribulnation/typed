"""Exchange endpoint base: RPC-shaped, wallet-signed, reachable over HTTP or the shared
WebSocket connection. See `spec/core.md` for the full surface writeup.

Every `exchange.*` operation posts a signed `{action, nonce, signature, vaultAddress,
expiresAfter}` envelope to one fixed surface -- `path` (`RpcEndpointSpec.path`, e.g.
`"cancel"`, `"perpDeploy.registerAsset2"`) names the wire `action.type` (its first dotted
segment) and, for a nested sub-action, the further wrapper key(s) the rest of the dotted
path nests the flat `request` fields under (`docs/spec/authoring.md` rule 0's own worked
positional/nested-object cases -- this is the fixed, hand-written convention design §2
delegates that decision to). `vaultAddress`/`expiresAfter`/`nonce` are envelope-level
concerns, not action fields, so a caller-facing `request` declares them (design §7 has no
other channel for a per-call generated parameter) and this method pops them back off
before building the action -- except `vaultTransfer`, whose own action genuinely reuses
both as real action fields (declared `meta: {"envelope_overlap": true}`; see `Meta`).
"""

from typing_extensions import Any, Literal, Mapping, NotRequired, Self, TypedDict, TypeVar, cast
from types import UnionType
from dataclasses import dataclass
from datetime import datetime, timedelta

from eth_account.account import Account
from eth_account.signers.local import LocalAccount
from typed_core.exceptions import ApiError, AuthError
from typed_core.decimals import PlainDecimal
from typed_core.http import HttpClient
from typed_core.validation import validator

from typed_hyperliquid.core.endpoint.rpc import RpcClient, RpcEndpoint
from typed_hyperliquid.core.types import timestamp_millis
from typed_hyperliquid.core.urls import http_base_url, ws_url as resolve_ws_url
from typed_hyperliquid.core.wire import dump_request
from typed_hyperliquid.core.ws import SocketClient

from .auth import sign_l1_action, sign_user_signed_action, stringify_decimals
from .signed import DefaultResult, SignedAction, sign_action
from .user_signed import USER_SIGNED_TYPES, UserSignedType
from .envelope import ExchangeResponse, OkResponse, ErrorResponse, raise_on_error
from .transport.http import ExchangeHttpClient
from .transport.ws import ExchangeSocketClient

T = TypeVar('T')

ExchangeClient = RpcClient
"""Transport for Hyperliquid exchange requests -- same shape as the shared `RpcClient`."""

Wallet = LocalAccount | str | bytes | int


def _parse_wallet(wallet: Wallet) -> LocalAccount:
  """Resolve a private key, byte string, or account object into a signer."""
  if isinstance(wallet, LocalAccount):
    return wallet
  return Account.from_key(wallet)


class Meta(TypedDict):
  """Per-call quirks `ExchangeCore.request` needs, matching `codegen/config.toml`'s
  `[cores.exchange].meta` JSON Schema exactly (design §2/§6, S27's own precedent for a
  hand-written type matching a spec-declared schema)."""

  scheme: NotRequired[Literal['l1', 'user_signed']]
  """Signing scheme. Defaults to `'l1'` when omitted."""
  action: NotRequired[Literal['ordinary', 'batched']]
  """`'batched'` on the four wire actions (`order`, `cancel`, `cancelByCloid`,
  `batchModify`) whose response carries a per-item `data.statuses` array rather than one
  single result -- S9 (`docs/production_standards.md`): a batched action's own top-level
  `status: "ok"` says nothing about whether any individual order/cancel/modify in the
  batch itself succeeded, so raising on it would either hide a real per-item error or
  false-positive on a mixed-result batch. These four keep returning the whole
  `ExchangeResponse[T]` envelope unraised; every other action raises via `raise_on_error`
  instead, narrowing its return type from `ExchangeResponse[T]` to `T`. Omitted (or
  `'ordinary'`) everywhere else."""
  envelope_overlap: NotRequired[bool]
  """`True` on the one action (`vaultTransfer`) whose own action already declares
  `vaultAddress`/`expiresAfter` as real action fields. Everywhere else, those two are
  purely envelope-level and popped off `values` before the action is built; here the same
  dumped value has to reach both the action body and the envelope."""
  action_nonce: NotRequired[bool]
  """`True` on an L1 action whose own body carries the envelope nonce as a `nonce` field
  (`agentSendAsset`): the venue requires the two to be equal, so the nonce (the caller's,
  or the current time) is written into the action before it is hashed."""


@dataclass(kw_only=True)
class ExchangeCore(RpcEndpoint):
  """Base for Hyperliquid exchange (signed) endpoint groups."""

  wallet: LocalAccount | None = None
  mainnet: bool = True
  ws_client: RpcClient | None = None
  """The alternate transport a per-call `transport='ws'` selects (`request`'s own
  `transport` parameter). Unset on an instance already built WS-only (`.ws_of`) -- there's
  nothing to switch to, so every call there must stay on the default `transport='http'`
  (`self.client` itself is the WS-backed transport in that case)."""

  async def request(
    self,
    request: Any = None,
    *,
    method: str | None = None,
    path: str,
    meta: Meta,
    validate: bool | None = None,
    request_type: type[Any] | UnionType | None = None,
    response_type: type[T] | UnionType | None = None,
    transport: Literal['http', 'ws'] = 'http',
  ) -> T:
    """Perform one signed `exchange` call: build and sign the wire action, POST or send
    the signed envelope over the requested transport, and validate/unwrap the reply.

    Args:
      request: The generated `Request` value, or `None` for a parameterless action.
      method: Unused -- `exchange` has exactly one wire operation (`POST /exchange`);
        kept only so this signature matches `InfoCore.request`'s.
      path: The wire action type, dotted for a nested sub-action.
      meta: `endpoint.meta`, checked against `codegen/config.toml`'s `[cores.exchange].meta`
        schema at spec-test time (design §2/§6) -- `scheme` selects the signing scheme;
        `action`/`envelope_overlap` select the batched-response and envelope-overlap
        branches below. `vault_scoped` (the one signing fact `meta` never carried) is
        read indirectly, via whether the endpoint's own `request` declares `vaultAddress`.
      validate: Per-call override of response validation.
      request_type: The generated request type, used to serialize `request`.
      response_type: The generated response type, used to validate the reply.
      transport: Which transport carries this call (S23, `docs/production_standards.md`)
        -- `self.client` (`'http'`, the default) or `self.ws_client` (`'ws'`). The
        exchange envelope response is byte-identical on both, so this changes nothing
        else about how the call is built or validated.

    Raises:
      AuthError: The client has no wallet.
      ValueError: `transport='ws'` was requested, but this instance has no WebSocket
        transport configured.
    """
    signed = sign_action(
      dump_request(request, request_type), path=path, meta=meta,
      wallet=self.require_wallet(), mainnet=self.mainnet,
    )
    return await self.send_action(
      signed, meta=meta, validate=validate, response_type=response_type, transport=transport,
    )

  def require_wallet(self) -> LocalAccount:
    """The wallet exchange actions are signed with.

    Raises:
      AuthError: The client was built for public use, without a wallet.
    """
    if self.wallet is None:
      raise AuthError(
        'Exchange is not available for public usage. Construct the client without '
        '`public=True` and provide a private key to use exchange methods.'
      )
    return self.wallet

  async def send_action(
    self,
    signed: SignedAction,
    *,
    meta: Meta,
    validate: bool | None = None,
    response_type: type[T] | UnionType | None = None,
    transport: Literal['http', 'ws'] = 'http',
  ) -> T:
    """Send one signed action as is, then validate and unwrap the reply.

    Args:
      signed: The signed action.
      meta: The endpoint's `Meta`; `action` selects the batched-response branch.
      validate: Per-call override of response validation.
      response_type: The generated response type, used to validate the reply.
      transport: Which transport carries this call.

    Raises:
      ValueError: `transport='ws'` was requested, but this instance has no WebSocket
        transport configured.
    """
    if transport == 'ws':
      if self.ws_client is None:
        raise ValueError('No WebSocket transport is configured for this Exchange client.')
      client = self.ws_client
    else:
      client = self.client
    result = await client.request(signed.body())
    should_validate = self.validate if validate is None else validate
    if meta.get('action') == 'batched':
      # The batched four (`order`/`cancel`/`cancelByCloid`/`batchModify`, each declaring
      # `meta: {"action": "batched"}`) never raise on the wire envelope's own `status`
      # (S9) -- the generated response_type IS the whole `{status, response}` envelope,
      # so it's validated directly, unwrapped by nothing.
      return (
        validator(cast(type, response_type)).python(result)
        if should_validate and response_type is not None
        else result
      )
    # Every other action's response_type is the unwrapped success shape (rule 6) -- so
    # `status`/`response` have to be read off the raw wire envelope first, raising on
    # `status: "err"` (S9) before the success value ever reaches response_type's own
    # validator, which was never built to accept the wrapping envelope at all.
    if isinstance(result, dict) and result.get('status') == 'err':
      raise ApiError(result.get('response'))
    value = result.get('response') if isinstance(result, dict) else result
    if not should_validate or response_type is None:
      return value  # type: ignore[return-value]
    return validator(cast(type, response_type)).python(value)

  def sign_withdraw3(
    self,
    amount: PlainDecimal | str,
    *,
    destination: str,
    signature_chain_id: str,
    time: datetime | None = None,
    nonce: int | None = None,
  ) -> SignedAction:
    """Sign a `withdraw3` (bridge withdrawal) without sending it. Takes the same arguments
    as `withdraw3`; send the result with `send_signed`.

    Signing makes no network call. Store the signed action before sending it: if the send
    fails or its outcome is unknown, sending the same signed action again cannot withdraw
    twice, because Hyperliquid accepts each nonce of a signer once. Look the withdrawal up
    by its `nonce` (`info.user_non_funding_ledger_updates`) to see whether it went through.

    Args:
      amount: USDC amount to withdraw, as a decimal string (e.g. "1" for 1 USDC).
      destination: Destination address, 42-character hexadecimal.
      signature_chain_id: Hex-encoded chain id used when signing the action, e.g. "0xa4b1" for Arbitrum.
      time: Action timestamp, which is also the nonce. Defaults to `nonce`, else the current time.
      nonce: Action nonce in epoch milliseconds. Defaults to the current time.

    Raises:
      AuthError: The client has no wallet.

    Examples:
      ```python
      signed = client.exchange.sign_withdraw3(
        '10', destination='0x...', signature_chain_id='0xa4b1'
      )
      save(dataclasses.asdict(signed))  # persist before sending
      await client.exchange.send_signed(signed)
      ```

    References:
      - [Official docs](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/exchange-endpoint#initiate-a-withdrawal-request)
    """
    # The generated module imports this one, so it is imported here, not at the top.
    from typed_hyperliquid.exchange import withdraw3

    request: withdraw3.Request = {
      'amount': amount, 'destination': destination, 'signatureChainId': signature_chain_id,
    }
    if time is not None:
      request['time'] = time
    if nonce is not None:
      request['nonce'] = nonce
    return sign_action(
      dump_request(request, withdraw3.Request), path='withdraw3', meta={'scheme': 'user_signed'},
      wallet=self.require_wallet(), mainnet=self.mainnet,
    )

  async def send_signed(
    self,
    signed: SignedAction,
    *,
    validate: bool | None = None,
    transport: Literal['http', 'ws'] = 'http',
  ) -> DefaultResult:
    """Send an action signed beforehand (`sign_withdraw3`) exactly as it was signed.

    Args:
      signed: The signed action.
      validate: Override this call's response validation; falls back to the client-level default when omitted.
      transport: Transport to send this call over.

    Raises:
      ApiError: The venue refused the action.
    """
    return await self.send_action(
      signed, meta={}, validate=validate, response_type=DefaultResult, transport=transport,
    )

  @classmethod
  def new(
    cls,
    client: RpcClient,
    *,
    exchange_ws_client: RpcClient | None = None,
    wallet: LocalAccount | None = None,
    mainnet: bool = True,
    validate: bool = True,
  ) -> Self:
    """Build an Exchange core forwarding a root client's already-built transports
    (design §5a) -- not meant to be called directly; `client.exchange`'s generated
    `@cached_property` calls this, forwarding `ClientBase`'s own same-named fields.

    Args:
      client: The active (HTTP-backed, by default) transport.
      exchange_ws_client: The alternate transport a per-call `transport='ws'` selects.
      wallet: Parsed signer, or `None` for a public-only client (every call then raises
        `AuthError`).
      mainnet: Use mainnet signing rules when true, testnet signing rules when false.
      validate: Validate responses.
    """
    return cls(
      client=client, ws_client=exchange_ws_client,
      wallet=wallet, mainnet=mainnet, validate=validate,
    )

  @classmethod
  def http(
    cls,
    wallet: Wallet,
    *,
    mainnet: bool = True,
    validate: bool = True,
    http: HttpClient | None = None,
    ws: SocketClient | None = None,
    base_url: str | None = None,
  ) -> Self:
    """Create an Exchange client, active over HTTP with an optional WebSocket alternate
    (a per-call `transport='ws'`) available on the same instance (S23).

    Args:
      wallet: Private key or account object used to sign exchange actions.
      mainnet: Use mainnet when true, testnet when false.
      validate: Validate responses.
      http: Shared HTTP transport.
      ws: Shared WebSocket transport, selected by a per-call `transport='ws'`. Omit to
        build an HTTP-only instance -- `transport='ws'` then raises `ValueError`.
      base_url: Custom HTTP API root. If provided, takes precedence over `mainnet`.
    """
    client = ExchangeHttpClient(base_url=base_url or http_base_url(mainnet), http=http or HttpClient())
    ws_client = ExchangeSocketClient(ws=ws) if ws is not None else None
    return cls(
      client=client, ws_client=ws_client,
      wallet=_parse_wallet(wallet), mainnet=mainnet, validate=validate,
    )

  @classmethod
  def ws_of(
    cls, wallet: Wallet, *, ws: SocketClient, mainnet: bool = True, validate: bool = True,
  ) -> Self:
    """Create an Exchange client active over an existing WebSocket transport.

    Args:
      wallet: Private key or account object used to sign exchange actions.
      ws: Shared WebSocket transport.
      mainnet: Use mainnet signing rules when true, testnet signing rules when false.
      validate: Validate responses.
    """
    client = ExchangeSocketClient(ws=ws)
    return cls(client=client, wallet=_parse_wallet(wallet), mainnet=mainnet, validate=validate)


__all__ = [
  'ExchangeClient',
  'ExchangeCore',
  'Meta',
  'DefaultResult',
  'SignedAction',
  'ExchangeResponse',
  'OkResponse',
  'ErrorResponse',
  'raise_on_error',
  'ExchangeHttpClient',
  'ExchangeSocketClient',
  'sign_l1_action',
  'sign_user_signed_action',
  'stringify_decimals',
  'USER_SIGNED_TYPES',
  'UserSignedType',
  'Wallet',
]
