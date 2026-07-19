"""Tests for the inventory service (direct hold lifecycle)."""

import pytest

from mercato.errors import ConflictError, InsufficientStockError, NotFoundError
from mercato.inventory.models import HoldStatus
from mercato.inventory.service import InventoryService


@pytest.fixture
def inv():
    service = InventoryService()
    service.receive("SKU-1", 20)
    return service


def test_receive_increases_on_hand(inv):
    inv.receive("SKU-1", 5)
    assert inv.on_hand("SKU-1") == 25


def test_available_equals_on_hand_minus_reserved(inv):
    inv.reserve("SKU-1", 8)
    assert inv.on_hand("SKU-1") == 20
    assert inv.reserved("SKU-1") == 8
    assert inv.available("SKU-1") == 12


def test_reserve_insufficient_raises(inv):
    with pytest.raises(InsufficientStockError):
        inv.reserve("SKU-1", 21)


def test_release_returns_availability(inv):
    hold = inv.reserve("SKU-1", 8)
    inv.release(hold.id)
    assert inv.available("SKU-1") == 20
    assert inv.get_hold(hold.id).status == HoldStatus.RELEASED


def test_release_is_idempotent(inv):
    hold = inv.reserve("SKU-1", 5)
    inv.release(hold.id)
    inv.release(hold.id)  # second release is a no-op
    assert inv.available("SKU-1") == 20


def test_commit_reduces_on_hand_and_reserved(inv):
    hold = inv.reserve("SKU-1", 6)
    inv.commit(hold.id)
    assert inv.on_hand("SKU-1") == 14
    assert inv.reserved("SKU-1") == 0
    assert inv.available("SKU-1") == 14


def test_commit_after_release_conflicts(inv):
    hold = inv.reserve("SKU-1", 6)
    inv.release(hold.id)
    with pytest.raises(ConflictError):
        inv.commit(hold.id)


def test_restock(inv):
    inv.restock("SKU-1", 10)
    assert inv.on_hand("SKU-1") == 30


def test_unknown_hold_raises(inv):
    with pytest.raises(NotFoundError):
        inv.release("hold_nope")


def test_low_stock_report(inv):
    inv.receive("SKU-2", 3)
    low = {item.sku for item in inv.low_stock(threshold=5)}
    assert "SKU-2" in low
    assert "SKU-1" not in low


def test_active_holds(inv):
    h1 = inv.reserve("SKU-1", 2)
    inv.reserve("SKU-1", 3)
    assert len(inv.active_holds("SKU-1")) == 2
    inv.release(h1.id)
    assert len(inv.active_holds("SKU-1")) == 1
