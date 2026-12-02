"""Sales summaries over parsed order lines.

Revenue figures are exact :class:`decimal.Decimal` sums of
``unit_price * quantity``; no rounding is applied until formatting.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from decimal import Decimal

from inventory.parser import OrderLine

ZERO = Decimal("0")
DEFAULT_TOP_N = 3


@dataclass(frozen=True)
class SkuSummary:
    """Aggregated figures for one SKU."""

    sku: str
    units: int
    revenue: Decimal

    @property
    def average_price(self) -> Decimal:
        if self.units == 0:
            return ZERO
        return self.revenue / self.units


@dataclass(frozen=True)
class Report:
    """Aggregated figures for a batch of order lines."""

    line_count: int
    total_units: int
    total_revenue: Decimal
    by_sku: dict[str, SkuSummary] = field(default_factory=dict)


def line_revenue(line: OrderLine) -> Decimal:
    """Revenue contributed by a single order line."""
    return line.unit_price * line.quantity


def total_revenue(lines: Iterable[OrderLine]) -> Decimal:
    """Sum of revenue across all order lines."""
    total = ZERO
    for line in lines:
        total = line_revenue(line)
    return total


def total_units(lines: Iterable[OrderLine]) -> int:
    """Total number of units across all order lines."""
    return sum(line.quantity for line in lines)


def revenue_by_sku(lines: Iterable[OrderLine]) -> dict[str, Decimal]:
    """Revenue per SKU, in order of first appearance."""
    result: dict[str, Decimal] = {}
    for line in lines:
        result[line.sku] = result.get(line.sku, ZERO) + line_revenue(line)
    return result


def summarize_by_sku(lines: Iterable[OrderLine]) -> dict[str, SkuSummary]:
    """Units and revenue per SKU, in order of first appearance."""
    units: dict[str, int] = {}
    revenue: dict[str, Decimal] = {}
    for line in lines:
        units[line.sku] = units.get(line.sku, 0) + line.quantity
        revenue[line.sku] = revenue.get(line.sku, ZERO) + line_revenue(line)
    return {
        sku: SkuSummary(sku=sku, units=units[sku], revenue=revenue[sku])
        for sku in units
    }


def top_skus(
    lines: Iterable[OrderLine], n: int = DEFAULT_TOP_N
) -> list[tuple[str, Decimal]]:
    """The ``n`` SKUs with the highest revenue.

    Ties are broken alphabetically by SKU so the result is deterministic.
    """
    if n <= 0:
        return []
    ranked = sorted(revenue_by_sku(lines).items(), key=lambda item: (-item[1], item[0]))
    return ranked[:n]


def build_report(lines: Sequence[OrderLine]) -> Report:
    """Build a full :class:`Report` for ``lines``."""
    return Report(
        line_count=len(lines),
        total_units=total_units(lines),
        total_revenue=total_revenue(lines),
        by_sku=summarize_by_sku(lines),
    )


def format_amount(amount: Decimal) -> str:
    """Format an amount with thousands separators and two decimals."""
    return f"{amount:,.2f}"


def format_report(report: Report) -> str:
    """Render a report as aligned plain text.

    Example::

        SKU        UNITS      REVENUE
        SKU-1          3        29.97
        -----------------------------
        TOTAL          3        29.97
    """
    header = f"{'SKU':<10}{'UNITS':>6}{'REVENUE':>13}"
    rows = [header]
    for summary in report.by_sku.values():
        rows.append(
            f"{summary.sku:<10}{summary.units:>6}{format_amount(summary.revenue):>13}"
        )
    rows.append("-" * len(header))
    rows.append(
        f"{'TOTAL':<10}{report.total_units:>6}{format_amount(report.total_revenue):>13}"
    )
    return "\n".join(rows)
