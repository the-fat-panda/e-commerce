"""Mercato — a lightweight commerce and order-management backend.

Mercato provides the domain services a small online store needs: a product
catalog, inventory with stock holds, a shopping cart, a pricing engine
(discounts, coupons and tax), an order lifecycle, simulated payments,
customer accounts and shipping estimates.

The package is intentionally framework-agnostic. Every service operates on
plain Python objects and in-memory repositories so it can be embedded in a
web app, a CLI, or a test harness without additional infrastructure.
"""

from mercato.money import Money
from mercato.app import Mercato, create_app
from mercato.errors import (
    MercatoError,
    NotFoundError,
    ValidationError,
    ConflictError,
    InsufficientStockError,
    PaymentError,
)

__version__ = "1.4.0"

__all__ = [
    "Money",
    "Mercato",
    "create_app",
    "MercatoError",
    "NotFoundError",
    "ValidationError",
    "ConflictError",
    "InsufficientStockError",
    "PaymentError",
    "__version__",
]
