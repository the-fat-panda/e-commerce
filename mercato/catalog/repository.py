"""In-memory product storage.

The repository owns product persistence and the SKU lookup index. It keeps a
map from every sellable SKU (product SKUs and variant SKUs alike) back to the
owning product so that ``find_by_sku`` is a single dictionary lookup regardless
of whether the SKU belongs to a variant.
"""

from __future__ import annotations

from typing import Dict, Iterator, List, Optional, Tuple

from mercato.catalog.models import Product, Variant
from mercato.errors import ConflictError, NotFoundError


class ProductRepository:
    """Stores products and maintains a SKU -> product index."""

    def __init__(self) -> None:
        self._by_id: Dict[str, Product] = {}
        self._sku_index: Dict[str, str] = {}  # sku -> product id

    def add(self, product: Product) -> Product:
        if product.id in self._by_id:
            raise ConflictError(f"Product {product.id} already exists")
        for sku in product.sellable_skus():
            if sku in self._sku_index:
                raise ConflictError(f"SKU {sku} is already registered")
        self._by_id[product.id] = product
        self._reindex(product)
        return product

    def _reindex(self, product: Product) -> None:
        # Drop any stale SKUs that used to point at this product, then re-add.
        stale = [sku for sku, pid in self._sku_index.items()
                 if pid == product.id]
        for sku in stale:
            del self._sku_index[sku]
        for sku in product.sellable_skus():
            self._sku_index[sku] = product.id

    def get(self, product_id: str) -> Product:
        try:
            return self._by_id[product_id]
        except KeyError:
            raise NotFoundError(f"Product {product_id} not found")

    def find_by_sku(self, sku: str) -> Tuple[Product, Optional[Variant]]:
        """Return ``(product, variant_or_None)`` for a sellable SKU."""
        product_id = self._sku_index.get(sku)
        if product_id is None:
            raise NotFoundError(f"SKU {sku} not found")
        product = self._by_id[product_id]
        if product.sku == sku:
            return product, None
        return product, product.variant(sku)

    def update(self, product: Product) -> Product:
        if product.id not in self._by_id:
            raise NotFoundError(f"Product {product.id} not found")
        self._by_id[product.id] = product
        self._reindex(product)
        return product

    def all(self) -> List[Product]:
        return list(self._by_id.values())

    def __iter__(self) -> Iterator[Product]:
        return iter(self._by_id.values())

    def __len__(self) -> int:
        return len(self._by_id)
