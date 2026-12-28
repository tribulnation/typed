"""Phoenix's programs: builds their instructions, and reads what they compute."""

from dataclasses import dataclass, field
from functools import cached_property

from ..core.node import Node
from .accounts import Accounts
from .collateral import Collateral
from .conditionals import Conditionals
from .flight import Flight
from .orders import Orders
from .twap import Twap
from .views import Views


@dataclass(frozen=True, kw_only=True)
class Contract:
  """Builds instructions for `transactions.sign`, without sending anything.

  Builders that need the exchange take it as data, `exchange = await client.exchange.get()`,
  which changes when a market is listed.
  """

  authority: str | None = None
  """The wallet that owns the trader accounts."""
  signer: str | None = None
  """The key that signs. By default, the wallet's own."""
  node: Node = field(default_factory=Node)
  """Only `views` calls it."""

  @cached_property
  def accounts(self) -> Accounts:
    """Registers and configures trader accounts."""
    return Accounts(authority=self.authority, signer=self.signer)

  @cached_property
  def collateral(self) -> Collateral:
    """Moves collateral in, out and between trader accounts."""
    return Collateral(authority=self.authority, signer=self.signer)

  @cached_property
  def conditionals(self) -> Conditionals:
    """Stop losses, take profits and other conditional orders."""
    return Conditionals(authority=self.authority, signer=self.signer)

  @cached_property
  def flight(self) -> Flight:
    """Orders that pay a builder."""
    return Flight(authority=self.authority, signer=self.signer)

  @cached_property
  def orders(self) -> Orders:
    """Places and cancels orders."""
    return Orders(authority=self.authority, signer=self.signer)

  @cached_property
  def twap(self) -> Twap:
    """Orders split over time."""
    return Twap(authority=self.authority, signer=self.signer)

  @cached_property
  def views(self) -> Views:
    """Reads what the exchange computes on-chain."""
    return Views(authority=self.authority, signer=self.signer, node=self.node)
