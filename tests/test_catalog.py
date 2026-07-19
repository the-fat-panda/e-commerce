"""Tests for the catalog service."""

import pytest

from mercato.catalog.models import Variant
from mercato.catalog.service import CatalogService
from mercato.errors import ConflictError, NotFoundError, ValidationError
from mercato.money import Money


@pytest.fixture
def catalog():
    return CatalogService()


def test_create_and_get_product(catalog):
    product = catalog.create_product("Wrench", Money.of("15"), "tools", sku="WR-1")
    assert catalog.get_product(product.id).name == "Wrench"
    assert product.sku == "WR-1"


def test_resolve_sku(catalog):
    catalog.create_product("Wrench", Money.of("15"), "tools", sku="WR-1")
    sellable = catalog.resolve("WR-1")
    assert sellable.sku == "WR-1"
    assert sellable.price == Money.of("15")


def test_resolve_variant(catalog):
    catalog.create_product(
        "T-Shirt", Money.of("20"), "apparel", sku="TS",
        variants=[
            Variant(sku="TS-S", name="Small", price=Money.of("20")),
            Variant(sku="TS-L", name="Large", price=Money.of("22")),
        ],
    )
    small = catalog.resolve("TS-S")
    large = catalog.resolve("TS-L")
    assert small.price == Money.of("20")
    assert large.price == Money.of("22")
    assert "Large" in large.name


def test_duplicate_sku_rejected(catalog):
    catalog.create_product("A", Money.of("1"), "x", sku="DUP")
    with pytest.raises(ConflictError):
        catalog.create_product("B", Money.of("2"), "x", sku="DUP")


def test_unknown_sku_raises(catalog):
    with pytest.raises(NotFoundError):
        catalog.resolve("NOPE")


def test_update_price(catalog):
    catalog.create_product("Wrench", Money.of("15"), "tools", sku="WR-1")
    catalog.update_price("WR-1", Money.of("18"))
    assert catalog.resolve("WR-1").price == Money.of("18")


def test_deactivate_hides_product(catalog):
    product = catalog.create_product("Wrench", Money.of("15"), "tools", sku="WR-1")
    catalog.deactivate(product.id)
    with pytest.raises(ValidationError):
        catalog.resolve("WR-1")


def test_search_by_name(catalog):
    catalog.create_product("Red Hammer", Money.of("10"), "tools", sku="H1")
    catalog.create_product("Blue Wrench", Money.of("12"), "tools", sku="W1")
    catalog.create_product("Screwdriver", Money.of("8"), "tools", sku="S1")
    page = catalog.search("hammer")
    assert len(page.items) == 1
    assert page.items[0].sku == "H1"


def test_search_by_category(catalog):
    catalog.create_product("Hammer", Money.of("10"), "tools", sku="H1")
    catalog.create_product("Novel", Money.of("12"), "books", sku="B1")
    page = catalog.search(category="books")
    assert [p.sku for p in page.items] == ["B1"]


def test_list_by_category_excludes_inactive(catalog):
    p1 = catalog.create_product("Hammer", Money.of("10"), "tools", sku="H1")
    catalog.create_product("Wrench", Money.of("12"), "tools", sku="W1")
    catalog.deactivate(p1.id)
    skus = {p.sku for p in catalog.list_by_category("tools")}
    assert skus == {"W1"}
