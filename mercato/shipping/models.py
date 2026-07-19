"""Shipping domain models."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum

from mercato.money import Money


class ShippingMethod(str, Enum):
    STANDARD = "standard"
    EXPRESS = "express"
    OVERNIGHT = "overnight"


@dataclass(frozen=True)
class ShipmentQuote:
    """A shipping option: how much, how it ships, and when it arrives."""

    method: ShippingMethod
    cost: Money
    transit_days: int
    estimated_delivery: date
    zone: str

    @property
    def is_free(self) -> bool:
        return self.cost.is_zero()
