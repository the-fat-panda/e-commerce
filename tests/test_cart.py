"""Tests for the cart service and model."""

import pytest

from mercato.cart.models import LineOption
from mercato.errors import ValidationError
from mercato.money import Money
from mercato.pricing.discounts import Coupon


def test_new_cart_is_empty(app):
    cart = app.new_cart()
    assert cart.is_empty()
    assert cart.item_count() == 0


def test_add_item_resolves_price_and_name(app):
    cart = app.new_cart()
    line = app.carts.add_item(cart, "HAM-1", 2)
    assert line.name == "Claw Hammer"
    assert line.unit_price == Money.of("20")
    assert cart.item_count() == 2


def test_adding_same_sku_merges_quantity(app):
    cart = app.new_cart()
    app.carts.add_item(cart, "HAM-1", 1)
    app.carts.add_item(cart, "HAM-1", 2)
    assert len(cart.lines) == 1
    assert cart.item_count() == 3


def test_subtotal_without_options(app):
    cart = app.new_cart()
    app.carts.add_item(cart, "HAM-1", 2)   # 2 x $20
    app.carts.add_item(cart, "TAPE-1", 1)  # 1 x $12
    assert cart.subtotal() == Money.of("52")


def test_subtotal_includes_line_options(app):
    cart = app.new_cart()
    app.carts.add_item(
        cart, "HAM-1", 1,
        options=[LineOption("Engraving", Money.of("5"))],
    )
    # $20 hammer + $5 engraving
    assert cart.subtotal() == Money.of("25")


def test_update_quantity(app):
    cart = app.new_cart()
    app.carts.add_item(cart, "HAM-1", 1)
    cart.update_quantity("HAM-1", 4)
    assert cart.item_count() == 4
    assert cart.subtotal() == Money.of("80")


def test_remove_line(app):
    cart = app.new_cart()
    app.carts.add_item(cart, "HAM-1", 1)
    app.carts.add_item(cart, "TAPE-1", 1)
    cart.remove_line("TAPE-1")
    assert cart.subtotal() == Money.of("20")
    assert len(cart.lines) == 1


def test_currency_mismatch_rejected(app):
    app.catalog.create_product(
        "Import", Money(1000, "EUR"), "tools", sku="EUR-1")
    app.inventory.receive("EUR-1", 5)
    cart = app.new_cart()  # USD cart
    with pytest.raises(ValidationError):
        app.carts.add_item(cart, "EUR-1", 1)


def test_preview_applies_single_coupon(app):
    cart = app.new_cart()
    app.carts.add_item(cart, "HAM-1", 2)  # $40
    app.carts.apply_coupon(cart, Coupon.percentage("SAVE10", 10))
    quote = app.carts.preview(cart)
    assert quote.subtotal == Money.of("40")
    assert quote.discount == Money.of("4")
    assert quote.total == Money.of("36")


def test_clear_empties_cart(app):
    cart = app.new_cart()
    app.carts.add_item(cart, "HAM-1", 1)
    app.carts.apply_coupon(cart, Coupon.percentage("SAVE10", 10))
    cart.clear()
    assert cart.is_empty()
    assert cart.coupons == []
