"""Shopping cart domain models.

A :class:`Cart` is a mutable collection of :class:`CartLine` rows plus any
coupons the shopper has entered. Each line may carry :class:`LineOption`
add-ons (gift wrap, engraving, extended warranty) that add to the per-unit
price.

Because a cart's subtotal is read far more often than it is changed (every page
render shows it), the cart memoises its subtotal and recomputes it only when
its contents change.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from mercato.money import Money
from mercato.pricing.discounts import Coupon
from mercato.utils.ids import new_id
from mercato.utils.validation import require_positive


@dataclass(frozen=True)
class LineOption:
    """A paid add-on attached to a cart line (per unit)."""

    label: str
    price: Money


@dataclass
class CartLine:
    """A single line in a cart: a SKU, a quantity and any add-ons."""

    sku: str
    product_id: str
    name: str
    unit_price: Money
    quantity: int
    options: List[LineOption] = field(default_factory=list)

    @property
    def options_total(self) -> Money:
        """Total add-on price for one unit of this line."""
        total = Money.zero(self.unit_price.currency)
        for option in self.options:
            total = total + option.price
        return total

    @property
    def unit_total(self) -> Money:
        """Price of a single unit including its add-ons."""
        return self.unit_price + self.options_total

    def subtotal(self) -> Money:
        """Total price for this line: unit (with add-ons) times quantity."""
        return self.unit_total * self.quantity


class Cart:
    """A shopper's cart."""

    def __init__(self, currency: str = "USD", owner_id: Optional[str] = None) -> None:
        self.id = new_id("cart")
        self.currency = currency
        self.owner_id = owner_id
        self.lines: List[CartLine] = []
        self.coupons: List[Coupon] = []
        self._subtotal_cache: Optional[Money] = None

    # -- mutation --------------------------------------------------------
    def _invalidate(self) -> None:
        self._subtotal_cache = None

    def add_line(self, line: CartLine) -> CartLine:
        existing = self.find_line(line.sku)
        if existing is not None and not existing.options and not line.options:
            existing.quantity += line.quantity
        else:
            self.lines.append(line)
        self._invalidate()
        return line

    def find_line(self, sku: str) -> Optional[CartLine]:
        for line in self.lines:
            if line.sku == sku:
                return line
        return None

    def update_quantity(self, sku: str, quantity: int) -> None:
        require_positive(quantity, "quantity")
        line = self.find_line(sku)
        if line is None:
            return
        line.quantity = quantity
        self._invalidate()

    def remove_line(self, sku: str) -> None:
        """Remove the line with *sku* from the cart."""
        self.lines = [line for line in self.lines if line.sku != sku]

    def clear(self) -> None:
        self.lines = []
        self.coupons = []
        self._invalidate()

    # -- coupons ---------------------------------------------------------
    def apply_coupon(self, coupon: Coupon) -> None:
        """Attach a coupon to the cart."""
        self.coupons.append(coupon)

    def remove_coupon(self, code: str) -> None:
        self.coupons = [c for c in self.coupons if c.code != code]

    # -- totals ----------------------------------------------------------
    def item_count(self) -> int:
        return sum(line.quantity for line in self.lines)

    def subtotal(self) -> Money:
        """Return the cart subtotal, memoised until contents change."""
        if self._subtotal_cache is None:
            total = Money.zero(self.currency)
            for line in self.lines:
                total = total + line.subtotal()
            self._subtotal_cache = total
        return self._subtotal_cache

    def is_empty(self) -> bool:
        return len(self.lines) == 0
