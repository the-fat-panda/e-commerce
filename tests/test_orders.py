"""Tests for the order lifecycle."""

import pytest

from mercato.errors import ConflictError, ValidationError
from mercato.money import Money
from mercato.orders.models import OrderStatus

GOOD_CARD = "4111111111111234"


def _cart_with(app, sku="HAM-1", qty=2):
    cart = app.new_cart()
    app.carts.add_item(cart, sku, qty)
    return cart


def test_checkout_creates_pending_order_and_reserves_stock(app, customer):
    cart = _cart_with(app, "HAM-1", 2)
    order = app.orders.checkout(cart, user_id=customer.id,
                                address=customer.default_address())
    assert order.status == OrderStatus.PENDING
    assert order.pricing.total == Money.of("40")
    assert app.inventory.available("HAM-1") == 48  # 50 on hand, 2 reserved


def test_checkout_empty_cart_rejected(app):
    with pytest.raises(ValidationError):
        app.orders.checkout(app.new_cart())


def test_pay_captures_and_advances(app):
    order = app.orders.checkout(_cart_with(app))
    payment = app.orders.pay(order.id, GOOD_CARD)
    assert order.status == OrderStatus.PAID
    assert payment.amount == order.pricing.total


def test_pay_twice_rejected(app):
    order = app.orders.checkout(_cart_with(app))
    app.orders.pay(order.id, GOOD_CARD)
    with pytest.raises(ConflictError):
        app.orders.pay(order.id, GOOD_CARD)


def test_fulfill_commits_stock(app):
    order = app.orders.checkout(_cart_with(app, "HAM-1", 2))
    app.orders.pay(order.id, GOOD_CARD)
    app.orders.fulfill(order.id)
    assert order.status == OrderStatus.FULFILLED
    assert app.inventory.on_hand("HAM-1") == 48


def test_fulfill_before_pay_rejected(app):
    order = app.orders.checkout(_cart_with(app))
    with pytest.raises(ConflictError):
        app.orders.fulfill(order.id)


def test_cancel_pending_order(app):
    order = app.orders.checkout(_cart_with(app))
    app.orders.cancel(order.id)
    assert order.status == OrderStatus.CANCELLED


def test_cancel_fulfilled_order_rejected(app):
    order = app.orders.checkout(_cart_with(app))
    app.orders.pay(order.id, GOOD_CARD)
    app.orders.fulfill(order.id)
    with pytest.raises(ConflictError):
        app.orders.cancel(order.id)


def test_single_refund_restocks(app):
    order = app.orders.checkout(_cart_with(app, "HAM-1", 2))
    app.orders.pay(order.id, GOOD_CARD)
    app.orders.fulfill(order.id)
    refund = app.orders.refund_order(order.id)
    assert order.status == OrderStatus.REFUNDED
    assert refund.amount == order.pricing.total
    assert order.refunded_total == order.pricing.total
    assert app.inventory.on_hand("HAM-1") == 50  # restocked


def test_describe_non_empty_order(app):
    cart = app.new_cart()
    app.carts.add_item(cart, "HAM-1", 1)
    app.carts.add_item(cart, "TAPE-1", 1)
    order = app.orders.checkout(cart)
    title = app.orders.describe(order.id)
    assert "Claw Hammer" in title
    assert "1 more" in title


def test_receipt_matches_paid_total(app):
    order = app.orders.checkout(_cart_with(app, "HAM-1", 2))
    receipt = app.orders.receipt(order.id)
    assert receipt["total"] == order.pricing.total.format()
    assert len(receipt["lines"]) == 1


def test_reorder_reproduces_items(app, customer):
    order = app.orders.checkout(_cart_with(app, "HAM-1", 3),
                                user_id=customer.id)
    new_cart = app.orders.reorder(order.id)
    assert new_cart.item_count() == 3
    assert new_cart.lines[0].sku == "HAM-1"


def test_list_for_user_paginates(app, customer):
    for _ in range(3):
        app.orders.checkout(_cart_with(app, "HAM-1", 1), user_id=customer.id)
    page = app.orders.list_for_user(customer.id, page=1, per_page=2)
    assert page.total == 3
    assert len(page.items) == 2
