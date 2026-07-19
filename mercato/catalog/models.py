"""Catalog domain models.

A :class:`Product` is a sellable concept ("Trailhead Running Shoe"). A product
may have one or more :class:`Variant` rows (size 9 / size 10, red / blue), each
with its own stock-keeping unit and price. Products without explicit variants
are sold as a single unit identified by the product's own SKU.

:class:`Sellable` is a flattened, resolved reference to a specific purchasable
unit — either a variant or a bare product — carrying the SKU, display name,
price and weight the rest of the system needs. Services generally deal in
``Sellable`` values so they never have to branch on "does this product have
variants".
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional

from mercato.money import Money
from mercato.utils.dates import utcnow
from mercato.utils.ids import slugify


@dataclass
class Category:
    """A catalog category. Categories may nest via ``parent_slug``."""

    slug: str
    name: str
    parent_slug: Optional[str] = None

    @classmethod
    def create(cls, name: str, parent_slug: Optional[str] = None) -> "Category":
        return cls(slug=slugify(name), name=name, parent_slug=parent_slug)


@dataclass
class Variant:
    """A specific purchasable configuration of a product."""

    sku: str
    name: str
    price: Money
    weight_grams: int = 0
    attributes: Dict[str, str] = field(default_factory=dict)
    active: bool = True


@dataclass
class Product:
    """A catalog product, optionally with variants."""

    id: str
    sku: str
    name: str
    price: Money
    category: str
    description: str = ""
    weight_grams: int = 0
    is_digital: bool = False
    active: bool = True
    attributes: Dict[str, str] = field(default_factory=dict)
    variants: List[Variant] = field(default_factory=list)
    created_at: datetime = field(default_factory=utcnow)

    @property
    def has_variants(self) -> bool:
        return len(self.variants) > 0

    @property
    def currency(self) -> str:
        return self.price.currency

    def variant(self, sku: str) -> Variant:
        """Return the variant with *sku* or raise ``KeyError``."""
        for v in self.variants:
            if v.sku == sku:
                return v
        raise KeyError(sku)

    def sellable_skus(self) -> List[str]:
        if self.has_variants:
            return [v.sku for v in self.variants]
        return [self.sku]


@dataclass(frozen=True)
class Sellable:
    """A resolved, purchasable unit — flat view over product/variant."""

    product_id: str
    sku: str
    name: str
    price: Money
    weight_grams: int
    is_digital: bool
    category: str

    @classmethod
    def from_product(cls, product: Product,
                     variant: Optional[Variant] = None) -> "Sellable":
        if variant is not None:
            name = f"{product.name} — {variant.name}"
            return cls(
                product_id=product.id,
                sku=variant.sku,
                name=name,
                price=variant.price,
                weight_grams=variant.weight_grams or product.weight_grams,
                is_digital=product.is_digital,
                category=product.category,
            )
        return cls(
            product_id=product.id,
            sku=product.sku,
            name=product.name,
            price=product.price,
            weight_grams=product.weight_grams,
            is_digital=product.is_digital,
            category=product.category,
        )
