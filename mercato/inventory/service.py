"""Inventory service: receiving stock, holds, commits and returns."""

from __future__ import annotations

from typing import Dict, List, Optional

from mercato.errors import ConflictError, InsufficientStockError, NotFoundError
from mercato.inventory.models import Hold, HoldStatus, StockItem
from mercato.utils.ids import new_id
from mercato.utils.validation import require_positive


class InventoryService:
    """Tracks stock levels and reservations for every SKU."""

    def __init__(self) -> None:
        self._stock: Dict[str, StockItem] = {}
        self._holds: Dict[str, Hold] = {}

    # -- stock levels ----------------------------------------------------
    def _item(self, sku: str) -> StockItem:
        item = self._stock.get(sku)
        if item is None:
            raise NotFoundError(f"No stock record for SKU {sku}")
        return item

    def receive(self, sku: str, quantity: int) -> StockItem:
        """Add physical stock for a SKU, creating the record if needed."""
        require_positive(quantity, "quantity")
        item = self._stock.get(sku)
        if item is None:
            item = StockItem(sku=sku)
            self._stock[sku] = item
        item.on_hand += quantity
        return item

    def set_on_hand(self, sku: str, quantity: int) -> StockItem:
        item = self._stock.get(sku)
        if item is None:
            item = StockItem(sku=sku)
            self._stock[sku] = item
        item.on_hand = quantity
        return item

    def on_hand(self, sku: str) -> int:
        item = self._stock.get(sku)
        return item.on_hand if item else 0

    def reserved(self, sku: str) -> int:
        item = self._stock.get(sku)
        return item.reserved if item else 0

    def available(self, sku: str) -> int:
        item = self._stock.get(sku)
        return item.available if item else 0

    # -- holds -----------------------------------------------------------
    def reserve(self, sku: str, quantity: int) -> Hold:
        """Reserve ``quantity`` units, returning an active :class:`Hold`.

        Raises :class:`InsufficientStockError` when fewer units are available.
        """
        require_positive(quantity, "quantity")
        item = self._item(sku)
        if item.available < quantity:
            raise InsufficientStockError(sku, quantity, item.available)
        item.reserved += quantity
        hold = Hold(id=new_id("hold"), sku=sku, quantity=quantity)
        self._holds[hold.id] = hold
        return hold

    def get_hold(self, hold_id: str) -> Hold:
        hold = self._holds.get(hold_id)
        if hold is None:
            raise NotFoundError(f"Hold {hold_id} not found")
        return hold

    def release(self, hold_id: str) -> None:
        """Release an active hold, returning its units to availability."""
        hold = self._holds.get(hold_id)
        if hold is None:
            raise NotFoundError(f"Hold {hold_id} not found")
        if hold.status != HoldStatus.ACTIVE:
            return
        item = self._item(hold.sku)
        item.reserved -= hold.quantity
        hold.status = HoldStatus.RELEASED

    def commit(self, hold_id: str) -> None:
        """Commit a hold at fulfilment: physically remove the units.

        Both ``on_hand`` and ``reserved`` drop by the hold quantity, so
        ``available`` is unchanged (those units were never available anyway).
        """
        hold = self.get_hold(hold_id)
        if hold.status == HoldStatus.COMMITTED:
            return
        if hold.status == HoldStatus.RELEASED:
            raise ConflictError(f"Hold {hold_id} was already released")
        item = self._item(hold.sku)
        item.on_hand -= hold.quantity
        item.reserved -= hold.quantity
        hold.status = HoldStatus.COMMITTED

    def restock(self, sku: str, quantity: int) -> StockItem:
        """Return units to on-hand stock (e.g. after a refund)."""
        require_positive(quantity, "quantity")
        return self.receive(sku, quantity)

    # -- reporting -------------------------------------------------------
    def active_holds(self, sku: Optional[str] = None) -> List[Hold]:
        holds = [h for h in self._holds.values() if h.is_active]
        if sku is not None:
            holds = [h for h in holds if h.sku == sku]
        return holds

    def low_stock(self, threshold: int = 5) -> List[StockItem]:
        return [item for item in self._stock.values()
                if item.available <= threshold]
