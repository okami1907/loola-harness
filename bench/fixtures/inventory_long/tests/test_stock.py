import pytest

from inventory.stock import (
    InsufficientStockError,
    Inventory,
    StockError,
    UnknownSkuError,
)


@pytest.fixture
def inv():
    inventory = Inventory(low_stock_threshold=2)
    inventory.add_sku("A-1", on_hand=5)
    inventory.add_sku("B-2", on_hand=10)
    return inventory


def test_receive_adds_units_and_tracks_new_skus(inv):
    inv.receive("A-1", 3)
    inv.receive("C-3", 4)
    assert inv.on_hand("A-1") == 8
    assert inv.on_hand("C-3") == 4
    assert inv.skus() == ["A-1", "B-2", "C-3"]


def test_reserve_reduces_available(inv):
    inv.reserve("A-1", 2)
    inv.reserve("A-1", 1)
    assert inv.reserved("A-1") == 3
    assert inv.available("A-1") == 2
    assert inv.on_hand("A-1") == 5


def test_reserve_exactly_available_is_allowed(inv):
    inv.reserve("A-1", 5)
    assert inv.available("A-1") == 0


def test_reserve_more_than_available_is_rejected(inv):
    with pytest.raises(InsufficientStockError):
        inv.reserve("A-1", 6)
    assert inv.reserved("A-1") == 0


def test_reserve_after_partial_reservation_is_bounded(inv):
    inv.reserve("B-2", 7)
    with pytest.raises(InsufficientStockError):
        inv.reserve("B-2", 4)
    assert inv.available("B-2") == 3


def test_release_and_ship(inv):
    inv.reserve("B-2", 6)
    inv.release("B-2", 2)
    inv.ship("B-2", 4)
    assert inv.snapshot()["B-2"] == {"on_hand": 6, "reserved": 0, "available": 6}
    with pytest.raises(StockError):
        inv.release("B-2", 1)
    with pytest.raises(StockError):
        inv.ship("B-2", 1)


def test_unknown_sku_raises(inv):
    with pytest.raises(UnknownSkuError):
        inv.reserve("Z-9", 1)
    with pytest.raises(UnknownSkuError):
        inv.available("Z-9")


@pytest.mark.parametrize("quantity", [0, -1, True, 1.5])
def test_invalid_quantities_are_rejected(inv, quantity):
    with pytest.raises(StockError):
        inv.receive("A-1", quantity)


def test_reserve_many_is_all_or_nothing(inv):
    with pytest.raises(InsufficientStockError):
        inv.reserve_many({"A-1": 2, "B-2": 11})
    assert inv.reserved("A-1") == 0
    inv.reserve_many({"A-1": 2, "B-2": 10})
    assert inv.available("A-1") == 3
    assert inv.available("B-2") == 0


def test_low_stock_and_adjust(inv):
    inv.reserve("A-1", 3)
    assert inv.low_stock() == ["A-1"]
    inv.adjust("B-2", -8)
    assert inv.low_stock() == ["A-1", "B-2"]
    with pytest.raises(StockError):
        inv.adjust("A-1", -3)
