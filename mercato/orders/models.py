"""Order domain models.

An :class:`Order` bundles the lines a customer bought, a frozen
:class:`OrderPricing` snapshot (the numbers they agreed to pay), the shipping
address, and lifecycle state. Order lines mirror cart lines closely — they
snapshot the SKU, name, unit price and any paid add-ons at the moment of
purchase so the order is a faithful record even if the catalog changes later.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional

from mercato.cart.models import LineOption
from mercato.money import Money
from mercato.payments.models import Refund
from mercato.users.models import Address
from mercato.utils.dates import utcnow


class OrderStatus(str, Enum):
    DRAFT = "draft"
    PENDING = "pending"
    PAID = "paid"
    FULFILLED = "fulfilled"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"


@dataclass
class OrderLine:
    """A single purchased line, snapshotted at order time."""

    sku: str
    product_id: str
    name: str
    unit_price: Money
    quantity: int
    options: List[LineOption] = field(default_factory=list)
    hold_id: Optional[str] = None
    fulfilled: bool = False

    @property
    def options_total(self) -> Money:
        total = Money.zero(self.unit_price.currency)
        for option in self.options:
            total = total + option.price
        return total

    @property
    def unit_total(self) -> Money:
        return self.unit_price + self.options_total

    def subtotal(self) -> Money:
        return self.unit_total * self.quantity


@dataclass
class OrderPricing:
    """Frozen pricing for an order, captured from the checkout quote."""

    currency: str
    subtotal: Money
    discount: Money
    tax: Money
    shipping: Money
    total: Money


@dataclass
class Order:
    """A customer order and its lifecycle state."""

    id: str
    user_id: Optional[str]
    currency: str
    status: OrderStatus = OrderStatus.DRAFT
    lines: List[OrderLine] = field(default_factory=list)
    pricing: Optional[OrderPricing] = None
    shipping_address: Optional[Address] = None
    coupon_codes: List[str] = field(default_factory=list)
    holds: Dict[str, str] = field(default_factory=dict)  # sku -> hold id
    refunds: List[Refund] = field(default_factory=list)
    created_at: datetime = field(default_factory=utcnow)

    # -- derived ---------------------------------------------------------
    @property
    def item_count(self) -> int:
        return sum(line.quantity for line in self.lines)

    @property
    def total(self) -> Money:
        if self.pricing is not None:
            return self.pricing.total
        return Money.zero(self.currency)

    @property
    def refunded_total(self) -> Money:
        total = Money.zero(self.currency)
        for refund in self.refunds:
            total = total + refund.amount
        return total

    def is_open(self) -> bool:
        return self.status in (OrderStatus.DRAFT, OrderStatus.PENDING)
