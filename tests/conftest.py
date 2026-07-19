"""Shared pytest fixtures."""

from decimal import Decimal

import pytest

from mercato.app import Mercato
from mercato.money import Money
from mercato.pricing.tax import TaxPolicy


@pytest.fixture
def money():
    return Money.of


@pytest.fixture
def app():
    """A Mercato store with a small, known catalog and stock."""
    store = Mercato(tax_policy=TaxPolicy(default_rate=Decimal("0.00")))
    store.catalog.add_category("Tools")
    store.catalog.add_category("Books")

    store.catalog.create_product(
        "Claw Hammer", Money.of("20.00"), "tools", sku="HAM-1",
        weight_grams=600)
    store.catalog.create_product(
        "Tape Measure", Money.of("12.00"), "tools", sku="TAPE-1",
        weight_grams=200)
    store.catalog.create_product(
        "Woodworking Guide", Money.of("30.00"), "books", sku="BOOK-1",
        weight_grams=500)

    store.inventory.receive("HAM-1", 50)
    store.inventory.receive("TAPE-1", 80)
    store.inventory.receive("BOOK-1", 25)
    return store


@pytest.fixture
def customer(app):
    user = app.users.register("sam@example.com", "Sam Carter")
    app.users.add_address(
        user.id,
        line1="1 Maple Street",
        line2="Apt 2",
        city="Portland",
        state="OR",
        postal_code="97201",
        country="US",
        make_default=True,
    )
    return user
