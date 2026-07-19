"""Seed a Mercato store with realistic demo data.

Running ``seed(app)`` populates the catalog with a spread of products across a
few categories, sets initial stock, registers regional tax rates and creates a
handful of promotional coupons. It returns a small object with handles to the
created entities so example scripts and manual exploration have something to
work with.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Dict, List

from mercato.app import Mercato
from mercato.catalog.models import Variant
from mercato.money import Money
from mercato.pricing.discounts import Coupon


@dataclass
class SeededStore:
    app: Mercato
    products: Dict[str, str]  # sku -> product id
    coupons: Dict[str, Coupon]


# (sku, name, category, price, weight_g, stock, is_digital)
_PRODUCTS = [
    ("APP-TEE-001", "Trailhead Cotton Tee", "apparel", "24.00", 180, 120, False),
    ("APP-HOOD-002", "Summit Fleece Hoodie", "apparel", "68.00", 620, 60, False),
    ("APP-SOCK-003", "Merino Hiking Socks", "apparel", "16.50", 90, 300, False),
    ("FOOT-RUN-010", "Trailhead Running Shoe", "footwear", "129.00", 780, 40, False),
    ("FOOT-BOOT-011", "Backcountry Trail Boot", "footwear", "185.00", 1250, 25, False),
    ("GEAR-BOTL-020", "Insulated Water Bottle 1L", "gear", "34.00", 480, 200, False),
    ("GEAR-PACK-021", "Daybreak 22L Backpack", "gear", "89.00", 900, 55, False),
    ("GEAR-TENT-022", "Ridgeline 2P Tent", "gear", "249.00", 2400, 18, False),
    ("GEAR-LAMP-023", "Trailglow Headlamp", "gear", "39.00", 120, 140, False),
    ("HOME-MUG-030", "Enamel Camp Mug", "home", "18.00", 260, 220, False),
    ("HOME-BLNK-031", "Wool Camp Blanket", "home", "72.00", 1400, 45, False),
    ("BOOK-GUID-040", "National Trails Guidebook", "books", "28.00", 540, 90, False),
    ("BOOK-MAP-041", "Topographic Trail Map Set", "books", "22.00", 210, 110, False),
    ("DIGI-GC-050", "Digital Gift Card", "digital", "50.00", 0, 9999, True),
    ("DIGI-PLAN-051", "Trip Planning eBook", "digital", "12.00", 0, 9999, True),
]

# Products that carry configurable variants instead of a single SKU.
_VARIANT_PRODUCTS = [
    (
        "APP-JKT-004", "Alpine Shell Jacket", "apparel", "142.00", 540,
        [
            ("APP-JKT-004-S", "Small", "142.00", 520, 20),
            ("APP-JKT-004-M", "Medium", "142.00", 540, 30),
            ("APP-JKT-004-L", "Large", "148.00", 580, 25),
        ],
    ),
]


def seed(app: Mercato) -> SeededStore:
    """Populate *app* with demo catalog, stock, tax rates and coupons."""
    _seed_categories(app)
    products = _seed_products(app)
    _seed_tax(app)
    coupons = _seed_coupons()
    return SeededStore(app=app, products=products, coupons=coupons)


def _seed_categories(app: Mercato) -> None:
    for name in ["Apparel", "Footwear", "Gear", "Home", "Books", "Digital"]:
        app.catalog.add_category(name)


def _seed_products(app: Mercato) -> Dict[str, str]:
    products: Dict[str, str] = {}
    for sku, name, category, price, weight, stock, digital in _PRODUCTS:
        product = app.catalog.create_product(
            name=name,
            price=Money.of(price, app.currency),
            category=category,
            sku=sku,
            weight_grams=weight,
            is_digital=digital,
            description=f"{name} — part of the {category} collection.",
        )
        products[sku] = product.id
        if not digital:
            app.inventory.receive(sku, stock)
        else:
            app.inventory.receive(sku, stock)

    for sku, name, category, price, weight, variants in _VARIANT_PRODUCTS:
        variant_objs: List[Variant] = []
        for vsku, vname, vprice, vweight, vstock in variants:
            variant_objs.append(
                Variant(
                    sku=vsku,
                    name=vname,
                    price=Money.of(vprice, app.currency),
                    weight_grams=vweight,
                )
            )
        product = app.catalog.create_product(
            name=name,
            price=Money.of(price, app.currency),
            category=category,
            sku=sku,
            weight_grams=weight,
            variants=variant_objs,
        )
        products[sku] = product.id
        for vsku, _, _, _, vstock in variants:
            app.inventory.receive(vsku, vstock)

    return products


def _seed_tax(app: Mercato) -> None:
    app.tax_policy.default_rate = Decimal("0.00")
    app.tax_policy.region_rates.update({
        "CA": Decimal("0.0725"),
        "NY": Decimal("0.08875"),
        "TX": Decimal("0.0625"),
        "WA": Decimal("0.065"),
    })
    # Books are tax-exempt in this store's model.
    app.tax_policy.category_overrides.update({"books": Decimal("0.00")})


def _seed_coupons() -> Dict[str, Coupon]:
    return {
        "SAVE10": Coupon.percentage(
            "SAVE10", 10, description="10% off your order"),
        "WELCOME15": Coupon.percentage(
            "WELCOME15", 15, min_spend=Money.of("40"),
            description="15% off orders over $40"),
        "SPRING5": Coupon.fixed(
            "SPRING5", Money.of("5"), min_spend=Money.of("25"),
            description="$5 off orders of $25 or more"),
        "BIGSPENDER": Coupon.percentage(
            "BIGSPENDER", 20, min_spend=Money.of("200"),
            max_discount=Money.of("50"),
            description="20% off orders over $200, up to $50"),
    }
