"""Payment domain models."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Optional

from mercato.money import Money
from mercato.utils.dates import utcnow


class PaymentStatus(str, Enum):
    AUTHORIZED = "authorized"
    CAPTURED = "captured"
    DECLINED = "declined"
    REFUNDED = "refunded"
    PARTIALLY_REFUNDED = "partially_refunded"


@dataclass
class Refund:
    """A refund against a captured payment."""

    id: str
    amount: Money
    reason: str = ""
    created_at: datetime = field(default_factory=utcnow)


@dataclass
class Payment:
    """A payment record for an order."""

    id: str
    order_id: str
    amount: Money
    status: PaymentStatus
    last4: str = "0000"
    auth_code: Optional[str] = None
    refunds: List[Refund] = field(default_factory=list)
    created_at: datetime = field(default_factory=utcnow)

    @property
    def refunded_total(self) -> Money:
        total = Money.zero(self.amount.currency)
        for refund in self.refunds:
            total = total + refund.amount
        return total

    @property
    def net_captured(self) -> Money:
        return self.amount - self.refunded_total
