"""Cart service: build carts, add catalog items, and preview pricing."""

from __future__ import annotations

from typing import List, Optional

from mercato.cart.models import Cart, CartLine, LineOption
from mercato.catalog.models import Sellable
from mercato.catalog.service import CatalogService
from mercato.errors import ValidationError
from mercato.pricing.discounts import Coupon
from mercato.pricing.engine import PricingEngine, PricingLine, Quote
from mercato.money import Money
from mercato.utils.validation import require_positive


class CartService:
    """Operations on carts, backed by a catalog for price/name lookups."""

    def __init__(self, catalog: CatalogService,
                 engine: Optional[PricingEngine] = None) -> None:
        self.catalog = catalog
        self.engine = engine or PricingEngine()

    def new_cart(self, currency: str = "USD",
                 owner_id: Optional[str] = None) -> Cart:
        return Cart(currency=currency, owner_id=owner_id)

    def add_item(
        self,
        cart: Cart,
        sku: str,
        quantity: int = 1,
        *,
        options: Optional[List[LineOption]] = None,
    ) -> CartLine:
        """Resolve *sku* in the catalog and add it to the cart."""
        require_positive(quantity, "quantity")
        sellable: Sellable = self.catalog.resolve(sku)
        if sellable.price.currency != cart.currency:
            raise ValidationError(
                f"{sku} is priced in {sellable.price.currency}, "
                f"cart is {cart.currency}"
            )
        line = CartLine(
            sku=sellable.sku,
            product_id=sellable.product_id,
            name=sellable.name,
            unit_price=sellable.price,
            quantity=quantity,
            options=list(options or []),
        )
        return cart.add_line(line)

    def apply_coupon(self, cart: Cart, coupon: Coupon) -> None:
        cart.apply_coupon(coupon)

    def to_pricing_lines(self, cart: Cart) -> List[PricingLine]:
        """Convert cart lines into pricing-engine input rows."""
        lines: List[PricingLine] = []
        for line in cart.lines:
            lines.append(
                PricingLine(
                    sku=line.sku,
                    name=line.name,
                    unit_price=line.unit_price,
                    quantity=line.quantity,
                )
            )
        return lines

    def preview(
        self,
        cart: Cart,
        *,
        shipping: Optional[Money] = None,
        region: Optional[str] = None,
    ) -> Quote:
        """Price the current cart, applying any attached coupons."""
        lines = self.to_pricing_lines(cart)
        return self.engine.quote(
            lines,
            coupons=cart.coupons,
            shipping=shipping,
            region=region,
        )
