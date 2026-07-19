"""Catalog service: create/update products, resolve SKUs and search."""

from __future__ import annotations

from typing import List, Optional

from mercato.catalog.models import Category, Product, Sellable, Variant
from mercato.catalog.repository import ProductRepository
from mercato.errors import NotFoundError, ValidationError
from mercato.money import Money
from mercato.utils.ids import new_id
from mercato.utils.pagination import Page, paginate
from mercato.utils.validation import require_non_empty


class CatalogService:
    """High-level catalog operations over a :class:`ProductRepository`."""

    def __init__(self, repository: Optional[ProductRepository] = None) -> None:
        self.repository = repository or ProductRepository()
        self._categories: dict[str, Category] = {}

    # -- categories ------------------------------------------------------
    def add_category(self, name: str, parent_slug: Optional[str] = None) -> Category:
        category = Category.create(name, parent_slug)
        self._categories[category.slug] = category
        return category

    def categories(self) -> List[Category]:
        return list(self._categories.values())

    # -- products --------------------------------------------------------
    def create_product(
        self,
        name: str,
        price: Money,
        category: str,
        *,
        sku: Optional[str] = None,
        description: str = "",
        weight_grams: int = 0,
        is_digital: bool = False,
        attributes: Optional[dict] = None,
        variants: Optional[List[Variant]] = None,
    ) -> Product:
        require_non_empty(name, "name")
        require_non_empty(category, "category")
        product = Product(
            id=new_id("prod"),
            sku=sku or f"SKU-{new_id().upper()}",
            name=name,
            price=price,
            category=category,
            description=description,
            weight_grams=weight_grams,
            is_digital=is_digital,
            attributes=attributes or {},
            variants=variants or [],
        )
        return self.repository.add(product)

    def get_product(self, product_id: str) -> Product:
        return self.repository.get(product_id)

    def resolve(self, sku: str) -> Sellable:
        """Resolve a SKU to a purchasable :class:`Sellable` at current price.

        This always reflects the *current* catalog price. Callers that need a
        price frozen in time (an order line, say) must snapshot the value.
        """
        product, variant = self.repository.find_by_sku(sku)
        if not product.active:
            raise ValidationError(f"Product {product.id} is not available")
        return Sellable.from_product(product, variant)

    def update_price(self, sku: str, new_price: Money) -> Product:
        """Change the price of a product or one of its variants."""
        product, variant = self.repository.find_by_sku(sku)
        if variant is not None:
            variant.price = new_price
        else:
            product.price = new_price
        return self.repository.update(product)

    def deactivate(self, product_id: str) -> Product:
        product = self.repository.get(product_id)
        product.active = False
        return self.repository.update(product)

    # -- search ----------------------------------------------------------
    def search(
        self,
        query: str = "",
        *,
        category: Optional[str] = None,
        include_inactive: bool = False,
        page: int = 1,
        per_page: int = 20,
    ) -> Page[Product]:
        """Full-catalog search with optional category filter and paging."""
        needle = query.strip().lower()
        matches: List[Product] = []
        for product in self.repository:
            if not include_inactive and not product.active:
                continue
            if category is not None and product.category != category:
                continue
            if needle:
                haystack = f"{product.name} {product.description}".lower()
                if needle not in haystack:
                    continue
            matches.append(product)
        matches.sort(key=lambda p: p.name.lower())
        return paginate(matches, page=page, per_page=per_page)

    def list_by_category(self, category: str) -> List[Product]:
        return [p for p in self.repository
                if p.category == category and p.active]
