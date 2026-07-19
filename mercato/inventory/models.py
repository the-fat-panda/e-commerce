"""Inventory domain models.

Stock for a SKU is tracked as two numbers: ``on_hand`` (physical units in the
warehouse) and ``reserved`` (units promised to open orders but not yet shipped).
The quantity a shopper can actually buy is ``available = on_hand - reserved``.

A :class:`Hold` represents a reservation created at checkout. It moves units
from "available" to "reserved" without reducing ``on_hand``; the physical
decrement only happens when the hold is *committed* at fulfilment.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from mercato.utils.dates import utcnow


class HoldStatus(str, Enum):
    ACTIVE = "active"
    RELEASED = "released"
    COMMITTED = "committed"


@dataclass
class StockItem:
    """Physical and reserved counts for a single SKU."""

    sku: str
    on_hand: int = 0
    reserved: int = 0

    @property
    def available(self) -> int:
        return self.on_hand - self.reserved


@dataclass
class Hold:
    """A reservation of ``quantity`` units of ``sku``."""

    id: str
    sku: str
    quantity: int
    status: HoldStatus = HoldStatus.ACTIVE
    created_at: datetime = field(default_factory=utcnow)

    @property
    def is_active(self) -> bool:
        return self.status == HoldStatus.ACTIVE
