"""Sales tax calculation.

Tax is modelled as a set of named rates keyed by destination region, with an
optional per-category override (some jurisdictions zero-rate groceries or
books). The :class:`TaxPolicy` resolves the correct rate for a line and applies
it, rounding to the nearest minor unit.

Mercato's convention is that tax is charged on the amount the customer actually
pays for goods — i.e. the subtotal *after* order-level discounts and coupons.
Callers are responsible for passing the correct taxable base.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Dict, Optional

from mercato.money import Money


@dataclass(frozen=True)
class TaxRate:
    """A named tax rate expressed as a fraction (0.08 == 8%)."""

    region: str
    rate: Decimal

    def __post_init__(self) -> None:
        if self.rate < 0:
            raise ValueError("tax rate must not be negative")


@dataclass
class TaxPolicy:
    """Resolves and applies tax rates for a store.

    A default rate applies everywhere unless a region-specific rate is
    registered. Category overrides win over region rates for their category.
    """

    default_rate: Decimal = Decimal("0")
    region_rates: Dict[str, Decimal] = field(default_factory=dict)
    category_overrides: Dict[str, Decimal] = field(default_factory=dict)

    def rate_for(self, region: Optional[str] = None,
                 category: Optional[str] = None) -> Decimal:
        if category is not None and category in self.category_overrides:
            return self.category_overrides[category]
        if region is not None and region in self.region_rates:
            return self.region_rates[region]
        return self.default_rate

    def tax_on(self, taxable: Money, *, region: Optional[str] = None,
               category: Optional[str] = None) -> Money:
        """Compute tax on *taxable* for the resolved rate."""
        rate = self.rate_for(region=region, category=category)
        if rate == 0:
            return Money.zero(taxable.currency)
        return taxable.scale(rate)
