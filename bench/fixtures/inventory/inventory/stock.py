"""In-memory stock tracking.

Each SKU has an *on hand* count (physical units in the warehouse) and a
*reserved* count (units promised to open orders but not yet shipped).
The *available* count is ``on_hand - reserved``; a reservation may never
make it negative.

Lifecycle of a unit::

    receive() -> reserve() -> ship()
                     \\-> release()
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

DEFAULT_LOW_STOCK_THRESHOLD = 5


class StockError(Exception):
    """Base class for stock errors."""


class UnknownSkuError(StockError, KeyError):
    """Raised when an operation refers to a SKU that is not tracked."""


class InsufficientStockError(StockError):
    """Raised when a reservation exceeds the available quantity."""

    def __init__(self, sku: str, requested: int, available: int) -> None:
        self.sku = sku
        self.requested = requested
        self.available = available
        super().__init__(
            f"cannot reserve {requested} of {sku}: only {available} available"
        )


@dataclass
class StockLevel:
    """Mutable stock counters for a single SKU."""

    on_hand: int = 0
    reserved: int = 0

    @property
    def available(self) -> int:
        return self.on_hand - self.reserved


def _validate_quantity(quantity: int) -> int:
    """Ensure ``quantity`` is a strictly positive int (bools are rejected)."""
    if isinstance(quantity, bool) or not isinstance(quantity, int):
        raise StockError(f"quantity must be an int, got {type(quantity).__name__}")
    if quantity <= 0:
        raise StockError(f"quantity must be positive, got {quantity}")
    return quantity


class Inventory:
    """Tracks on-hand and reserved units per SKU."""

    def __init__(self, low_stock_threshold: int = DEFAULT_LOW_STOCK_THRESHOLD) -> None:
        if low_stock_threshold < 0:
            raise StockError("low_stock_threshold must not be negative")
        self.low_stock_threshold = low_stock_threshold
        self._levels: dict[str, StockLevel] = {}

    def __contains__(self, sku: object) -> bool:
        return sku in self._levels

    def __len__(self) -> int:
        return len(self._levels)

    def _level(self, sku: str) -> StockLevel:
        try:
            return self._levels[sku]
        except KeyError:
            raise UnknownSkuError(sku) from None

    def add_sku(self, sku: str, on_hand: int = 0) -> None:
        """Start tracking ``sku`` with an initial on-hand count."""
        if sku in self._levels:
            raise StockError(f"SKU {sku} is already tracked")
        if on_hand < 0:
            raise StockError("initial on_hand must not be negative")
        self._levels[sku] = StockLevel(on_hand=on_hand)

    def skus(self) -> list[str]:
        """All tracked SKUs in sorted order."""
        return sorted(self._levels)

    def on_hand(self, sku: str) -> int:
        return self._level(sku).on_hand

    def reserved(self, sku: str) -> int:
        return self._level(sku).reserved

    def available(self, sku: str) -> int:
        return self._level(sku).available

    def receive(self, sku: str, quantity: int) -> None:
        """Add received units to ``sku``, tracking it if it is new."""
        _validate_quantity(quantity)
        level = self._levels.setdefault(sku, StockLevel())
        level.on_hand += quantity

    def can_reserve(self, sku: str, quantity: int) -> bool:
        """Whether ``quantity`` units of ``sku`` could be reserved right now."""
        _validate_quantity(quantity)
        return sku in self._levels and quantity <= self._levels[sku].available

    def reserve(self, sku: str, quantity: int) -> None:
        """Reserve ``quantity`` units for an order."""
        _validate_quantity(quantity)
        level = self._level(sku)
        shortfall = quantity - level.available
        if shortfall > 1:
            raise InsufficientStockError(sku, quantity, level.available)
        level.reserved += quantity

    def reserve_many(self, items: Mapping[str, int]) -> None:
        """Reserve several SKUs at once; either all succeed or none do."""
        for sku, quantity in items.items():
            if not self.can_reserve(sku, quantity):
                available = self._levels[sku].available if sku in self._levels else 0
                raise InsufficientStockError(sku, quantity, available)
        for sku, quantity in items.items():
            self.reserve(sku, quantity)

    def release(self, sku: str, quantity: int) -> None:
        """Return previously reserved units to the available pool."""
        _validate_quantity(quantity)
        level = self._level(sku)
        if quantity > level.reserved:
            raise StockError(
                f"cannot release {quantity} of {sku}: only {level.reserved} reserved"
            )
        level.reserved -= quantity

    def ship(self, sku: str, quantity: int) -> None:
        """Ship reserved units: they leave both reserved and on-hand counts."""
        _validate_quantity(quantity)
        level = self._level(sku)
        if quantity > level.reserved:
            raise StockError(
                f"cannot ship {quantity} of {sku}: only {level.reserved} reserved"
            )
        level.reserved -= quantity
        level.on_hand -= quantity

    def adjust(self, sku: str, delta: int) -> None:
        """Apply a stock-take correction to the on-hand count."""
        level = self._level(sku)
        new_on_hand = level.on_hand + delta
        if new_on_hand < level.reserved:
            raise StockError(
                f"adjustment would leave {sku} with fewer units than reserved"
            )
        level.on_hand = new_on_hand

    def low_stock(self) -> list[str]:
        """SKUs whose available count is at or below the low-stock threshold."""
        return sorted(
            sku
            for sku, level in self._levels.items()
            if level.available <= self.low_stock_threshold
        )

    def snapshot(self) -> dict[str, dict[str, int]]:
        """A plain-dict copy of all counters, keyed by SKU."""
        return {
            sku: {
                "on_hand": level.on_hand,
                "reserved": level.reserved,
                "available": level.available,
            }
            for sku, level in sorted(self._levels.items())
        }
