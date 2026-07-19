"""End-to-end integration tests across the whole stack.

These exercise realistic shopper journeys through the composed application,
staying on the mainstream paths a typical order takes.
"""

import pytest

from mercato.money import Money
from mercato.orders.models import OrderStatus
from examples.seed import seed
from mercato.app import create_app

GOOD_CARD = "4111111111111234"


@pytest.fixture
def store():
    return seed(create_app())


def test_seeded_catalog_is_searchable(store):
    app = store.app
    page = app.catalog.search("backpack")
    assert any("Backpack" in p.name for p in page.items)


def test_full_purchase_journey(store):
    app = store.app
    user = app.users.register("casey@example.com", "Casey Kim")
    app.users.add_address(
        user.id, line1="9 Pine Rd", city="Boulder", state="CO",
        postal_code="80301", country="US", make_default=True)

    cart = app.new_cart(owner_id=user.id)
    app.carts.add_item(cart, "GEAR-BOTL-020", 1)   # $34
    app.carts.add_item(cart, "HOME-MUG-030", 2)    # 2 x $18

    order = app.orders.checkout(cart, user_id=user.id,
                                address=user.default_address())
    assert order.status == OrderStatus.PENDING
    assert order.pricing.subtotal == Money.of("70")

    app.orders.pay(order.id, GOOD_CARD)
    app.orders.fulfill(order.id)
    assert order.status == OrderStatus.FULFILLED

    # Inventory reflects the sale.
    assert app.inventory.on_hand("HOME-MUG-030") == 218  # 220 - 2


def test_coupon_reduces_total(store):
    app = store.app
    cart = app.new_cart()
    app.carts.add_item(cart, "GEAR-TENT-022", 1)   # $249
    app.carts.add_item(cart, "GEAR-BOTL-020", 1)   # $34  -> subtotal $283
    app.carts.apply_coupon(cart, store.coupons["BIGSPENDER"])  # 20%, cap $50
    quote = app.carts.preview(cart)
    assert quote.subtotal == Money.of("283")
    assert quote.discount == Money.of("50")  # 20% of $283 is $56.60, capped at $50
    assert quote.total == Money.of("233")


def test_reorder_from_history(store):
    app = store.app
    user = app.users.register("dana@example.com", "Dana Lee")
    cart = app.new_cart(owner_id=user.id)
    app.carts.add_item(cart, "GEAR-LAMP-023", 2)
    order = app.orders.checkout(cart, user_id=user.id)

    again = app.orders.reorder(order.id)
    assert again.item_count() == 2
    assert again.lines[0].sku == "GEAR-LAMP-023"
