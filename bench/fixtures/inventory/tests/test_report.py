from decimal import Decimal

from inventory.parser import OrderLine
from inventory.report import (
    build_report,
    format_report,
    line_revenue,
    revenue_by_sku,
    summarize_by_sku,
    top_skus,
    total_revenue,
    total_units,
)

LINES = [
    OrderLine("A-1", 3, Decimal("9.99")),
    OrderLine("B-2", 1, Decimal("25.00")),
    OrderLine("A-1", 2, Decimal("9.99")),
    OrderLine("C-3", 10, Decimal("0.50")),
]


def test_line_revenue():
    assert line_revenue(LINES[0]) == Decimal("29.97")


def test_total_revenue_of_empty_batch_is_zero():
    assert total_revenue([]) == Decimal("0")


def test_total_revenue_single_line():
    assert total_revenue([LINES[1]]) == Decimal("25.00")


def test_total_revenue_sums_all_lines():
    assert total_revenue(LINES) == Decimal("79.95")


def test_total_units():
    assert total_units(LINES) == 16


def test_revenue_by_sku_merges_lines():
    assert revenue_by_sku(LINES) == {
        "A-1": Decimal("49.95"),
        "B-2": Decimal("25.00"),
        "C-3": Decimal("5.00"),
    }


def test_summarize_by_sku_average_price():
    summary = summarize_by_sku(LINES)["A-1"]
    assert summary.units == 5
    assert summary.average_price == Decimal("9.99")


def test_top_skus_orders_by_revenue_then_name():
    lines = LINES + [OrderLine("AA-0", 1, Decimal("5.00"))]
    assert top_skus(lines, n=2) == [("A-1", Decimal("49.95")), ("B-2", Decimal("25.00"))]
    assert [sku for sku, _ in top_skus(lines, n=4)] == ["A-1", "B-2", "AA-0", "C-3"]
    assert top_skus(lines, n=0) == []


def test_build_and_format_report():
    report = build_report(LINES)
    assert report.line_count == 4
    assert report.total_units == 16
    assert report.total_revenue == Decimal("79.95")
    text = format_report(report)
    assert text.splitlines()[0] == "SKU        UNITS      REVENUE"
    assert "A-1            5        49.95" in text
    assert text.splitlines()[-1] == "TOTAL         16        79.95"
