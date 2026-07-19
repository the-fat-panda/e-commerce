"""Application wiring.

:class:`Mercato` is a small composition root that instantiates every service
and wires their dependencies together. Applications construct one of these
(directly or via :func:`create_app`) and reach services through it, rather than
building the dependency graph by hand every time.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Optional

from mercato.cart.service import CartService
from mercato.catalog.service import CatalogService
from mercato.inventory.service import InventoryService
from mercato.orders.service import OrderService
from mercato.payments.gateway import SimulatedGateway
from mercato.payments.service import PaymentService
from mercato.pricing.engine import PricingEngine
from mercato.pricing.tax import TaxPolicy
from mercato.reviews.service import ReviewService
from mercato.shipping.service import ShippingService
from mercato.users.service import UserService


class Mercato:
    """A fully wired set of Mercato services sharing state."""

    def __init__(
        self,
        *,
        currency: str = "USD",
        tax_policy: Optional[TaxPolicy] = None,
        gateway: Optional[SimulatedGateway] = None,
    ) -> None:
        self.currency = currency
        self.tax_policy = tax_policy or TaxPolicy()

        self.catalog = CatalogService()
        self.inventory = InventoryService()
        self.users = UserService()
        self.shipping = ShippingService()
        self.reviews = ReviewService()

        self.pricing = PricingEngine(self.tax_policy, currency=currency)
        self.carts = CartService(self.catalog, self.pricing)
        self.payments = PaymentService(gateway=gateway)
        self.orders = OrderService(
            catalog=self.catalog,
            inventory=self.inventory,
            payments=self.payments,
            carts=self.carts,
        )

    def new_cart(self, owner_id: Optional[str] = None):
        return self.carts.new_cart(currency=self.currency, owner_id=owner_id)


def create_app(*, currency: str = "USD",
               default_tax_rate: str = "0.00") -> Mercato:
    """Construct a :class:`Mercato` with a flat default tax rate."""
    policy = TaxPolicy(default_rate=Decimal(default_tax_rate))
    return Mercato(currency=currency, tax_policy=policy)
