"""The part of gTrade's contract ABI that the client uses, and its encoding.

A function's selector and an event's topic are hashes of its signature: a contract that
still knows them takes the same arguments.
"""

from collections.abc import Sequence
from decimal import Decimal
from functools import cache

from eth_abi.abi import decode, encode
from eth_abi.exceptions import DecodingError
from eth_utils.crypto import keccak

from .exc import ValidationError

ORDER_ID = '(address,uint32)'
"""trader, order index"""
TRADE = (
  '(address,uint32,uint16,uint24,bool,bool,uint8,uint8,uint120,uint64,uint64,uint64,'
  'bool,uint160,uint24)'
)
"""user, index, pairIndex, leverage, long, isOpen, collateralIndex, tradeType,
collateralAmount, openPrice, tp, sl, isCounterTrade, positionSizeToken, unused"""
PENDING_ORDER = f'({TRADE},address,uint32,bool,uint8,uint32,uint16)'
"""trade, user, index, isOpen, orderType, createdBlock, maxSlippageP"""
PRICE_IMPACT = '(uint256,int256,int256,int256,int256,uint64)'
"""positionSizeToken, fixedSpreadP, cumulVolPriceImpactP, skewPriceImpactP,
totalPriceImpactP, priceAfterImpact"""
DECREASE = (
  f'(bool,uint256,uint256,uint256,uint256,{PRICE_IMPACT},int256,int256,int256,int256,'
  'uint256,uint256,int256,int256,uint120,uint24)'
)
"""isLeverageUpdate, positionSizeCollateralDelta, existingPositionSizeCollateral,
existingLiqPrice, newLiqPrice, priceImpact, and ten amounts that are not read"""

OPEN_TRADE = f'openTrade({TRADE},uint16,address)'
CLOSE_TRADE = 'closeTradeMarket(uint32,uint64)'
DECREASE_POSITION = 'decreasePositionSize(uint32,uint120,uint24,uint64)'
SET_CLOSING_SLIPPAGE = 'updateMaxClosingSlippageP(uint32,uint16)'
CANCEL_AFTER_TIMEOUT = 'cancelOrderAfterTimeout(uint32)'
CANCEL_OPEN_ORDER = 'cancelOpenOrder(uint32)'
DELEGATED = 'delegatedTradingAction(address,bytes)'
MULTICALL = 'multicall(bytes[])'

GET_COUNTERS = 'getCounters(address,uint8)'
GET_TRADE = 'getTrade(address,uint32)'
GET_PENDING_ORDER = f'getPendingOrder({ORDER_ID})'
GET_DELEGATE = 'getTradingDelegate(address)'
GET_TIMEOUT = 'getMarketOrdersTimeoutBlocks()'
FACET_ADDRESS = 'facetAddress(bytes4)'

ANSWER = f'({ORDER_ID},uint64,uint64,uint64,uint64)'
TRADING = (
  OPEN_TRADE,
  CLOSE_TRADE,
  DECREASE_POSITION,
  SET_CLOSING_SLIPPAGE,
  CANCEL_AFTER_TIMEOUT,
  CANCEL_OPEN_ORDER,
  DELEGATED,
  GET_DELEGATE,
  GET_TIMEOUT,
)
"""The functions that take orders."""
STORAGE = (GET_COUNTERS, GET_TRADE, GET_PENDING_ORDER)
"""The functions that read what is stored."""
CALLBACKS = (
  f'openTradeMarketCallback({ANSWER})',
  f'closeTradeMarketCallback({ANSWER})',
  f'decreasePositionSizeMarketCallback({ANSWER})',
)
"""The oracle's functions, which fill or cancel orders and emit how they ended."""

MARKET_ORDER_INITIATED = f'MarketOrderInitiated({ORDER_ID},address,uint16,bool)'
SIZE_UPDATE_INITIATED = f'PositionSizeUpdateInitiated({ORDER_ID},address,uint256,uint256,bool,uint256,uint256)'
MARKET_EXECUTED = (
  f'MarketExecuted({ORDER_ID},address,uint32,{TRADE},bool,uint256,uint256,uint256,'
  f'{PRICE_IMPACT},int256,uint256,uint256)'
)
OPEN_CANCELED = f'MarketOpenCanceled({ORDER_ID},address,uint256,uint8,uint256)'
CLOSE_CANCELED = f'MarketCloseCanceled({ORDER_ID},address,uint256,uint256,uint8)'
DECREASE_EXECUTED = (
  f'PositionSizeDecreaseExecuted({ORDER_ID},uint8,uint8,address,uint256,uint256,bool,'
  f'uint256,uint256,uint256,uint256,{DECREASE})'
)
TIMED_OUT = f'ChainlinkCallbackTimeout({ORDER_ID},uint256)'

ERRORS = (
  'Error(string)',
  'Panic(uint256)',
  'AboveMax()',
  'AllyNotActive()',
  'AlreadyActive()',
  'AlreadyBeingMarketClosed()',
  'AlreadyExists()',
  'AlreadyInactive()',
  'BelowMin()',
  'BlockOrder()',
  'BorrowingWrongExponent()',
  'BorrowingZeroGroup()',
  'CollateralAlreadyActive()',
  'CollateralAlreadyDisabled()',
  'CollateralNotActive()',
  'ConflictingPendingOrder(uint8)',
  'DelegateNotApproved()',
  'DelegatedActionNotAllowed()',
  'DepthBandsAboveMax()',
  'DepthBandsIncomplete()',
  'DoesntExist()',
  'DuplicateOrUnsortedPairIndices()',
  'EndLeverageTooHigh()',
  'EndLiqThresholdTooLow()',
  'ExpiryTooFar()',
  'FeeNotListed()',
  'FromBlockMismatch()',
  'GroupNotListed()',
  'InitError()',
  'InitializationFunctionReverted(address,bytes)',
  'InsufficientBalance()',
  'InsufficientCollateral()',
  'InvalidAddress()',
  'InvalidAddresses()',
  'InvalidAmount()',
  'InvalidCandle()',
  'InvalidCollateralIndex()',
  'InvalidCurrentPrice()',
  'InvalidDecreasePositionSizeInput()',
  'InvalidExpiryTimestamp()',
  'InvalidFacetCutAction()',
  'InvalidIncreasePositionSizeInput()',
  'InvalidInputLength()',
  'InvalidPoolType()',
  'InvalidShareSum()',
  'InvalidSignature()',
  'LookbackMismatch()',
  'MaxLiqSpreadPTooHigh()',
  'MaxSlippageZero()',
  'MinAnswersNotReached()',
  'MissingCollaterals()',
  'NewPositionSizeSmaller()',
  'NoOrder()',
  'NoPendingRewards()',
  'NoPendingTriggerRewards()',
  'NoSl()',
  'NoTp()',
  'NoTrade()',
  'NotAllowed()',
  'NotAuthorized()',
  'NotContract()',
  'NotFound()',
  'NotWrappedNativeToken()',
  'NotYourOrder()',
  'OracleAlreadyListed()',
  'Overflow()',
  'PairAlreadyListed()',
  'PairAndCurrentPriceLengthMismatch()',
  'PairIndexMismatchBetweenSigners()',
  'PairLengthMismatchBetweenSigners()',
  'PairNotListed()',
  'Paused()',
  'PendingOrderNotOpen()',
  'PendingTrigger()',
  'PointsOverflow()',
  'PriceImpactTooHigh()',
  'PriceZero()',
  'ReentrancyGuardReentrantCall()',
  'RequestAlreadyPending()',
  'SourceNotOracleOfRequest()',
  'StakingCooldownActive()',
  'StartLeverageTooLow()',
  'StartLiqThresholdTooHigh()',
  'TimeoutBlocksZero()',
  'TradeInfoCollateralPriceUsdZero()',
  'TradeOpenPriceZero()',
  'TradePairNotListed()',
  'TradePositionSizeZero()',
  'TradeSlInvalid()',
  'TradeTpInvalid()',
  'TransferAndCallToOracleFailed()',
  'UnsupportedChain()',
  'WaitTimeout()',
  'WrongAccess()',
  'WrongCollateralUsdDecimals()',
  'WrongDepthBandsOrder()',
  'WrongFeeTier()',
  'WrongFees()',
  'WrongFromBlock()',
  'WrongIndex()',
  'WrongLength()',
  'WrongLeverage()',
  'WrongLeverages()',
  'WrongLiqParamsLeverages()',
  'WrongLiqParamsThresholds()',
  'WrongOrder()',
  'WrongOrderType()',
  'WrongParams()',
  'WrongSignaturesCount()',
  'WrongSignerIdOrder()',
  'WrongSl()',
  'WrongTp()',
  'WrongTradeType()',
  'WrongWindowsCount()',
  'WrongWindowsDuration()',
  'ZeroAddress()',
  'ZeroValue()',
)
"""Every error the contract declares, after the two built into the language."""


@cache
def selector(signature: str) -> bytes:
  """The four bytes that name a function or an error."""
  return keccak(text=signature)[:4]


@cache
def topic(event: str) -> str:
  """The first topic of an event's logs."""
  return '0x' + keccak(text=event).hex()


def arguments(signature: str) -> Sequence[str]:
  """The types between the parentheses of a signature."""
  types: list[str] = []
  depth, start = 0, signature.index('(') + 1
  for i in range(start, len(signature)):
    char = signature[i]
    if depth == 0 and char in ',)':
      if i > start:
        types.append(signature[start:i])
      start = i + 1
    elif char == '(':
      depth += 1
    elif char == ')':
      depth -= 1
  return types


def call(signature: str, *values: object) -> bytes:
  """The calldata of a function call."""
  return selector(signature) + encode(arguments(signature), values)


def decode_values(types: Sequence[str], data: bytes) -> tuple:
  """Decode what the contract answered.

  Raises:
    ValidationError: It is something else.
  """
  try:
    return decode(types, data)
  except DecodingError as error:
    raise ValidationError(f'The contract answered with no {types}') from error


def error_name(data: object) -> str | None:
  """The name of the contract's error in a refused call's `data`; `None` for any other."""
  if isinstance(data, str):
    for error in ERRORS:
      if data.startswith('0x' + selector(error).hex()):
        return error.partition('(')[0]


def units(value: Decimal | int, *, decimals: int, bits: int, name: str) -> int:
  """`value` as the contract holds it: an integer with `decimals` decimals.

  Raises:
    ValueError: It is not positive, has more decimals, or does not fit in `bits` bits.
  """
  if not isinstance(value, (Decimal, int)):
    raise TypeError(f'`{name}` is a Decimal, not {value!r}')
  scaled = Decimal(value).scaleb(decimals)
  if not (scaled.is_finite() and scaled == scaled.to_integral_value()):
    raise ValueError(f'`{name}` takes at most {decimals} decimals: {value}')
  if not 0 < scaled < 2**bits:
    raise ValueError(f'`{name}` is out of range: {value}')
  return int(scaled)
