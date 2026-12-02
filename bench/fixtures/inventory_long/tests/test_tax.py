from decimal import Decimal

import pytest

from inventory.tax import (
    TaxError,
    TaxLine,
    describe,
    extract_tax,
    format_rate,
    gross_up,
    invoice_tax,
    is_exempt,
    known_regions,
    line_tax,
    normalize_region,
    rate_for,
    region_rate,
    tax_breakdown,
)


def test_normalize_region():
    assert normalize_region(" ca ") == "CA"
    with pytest.raises(TaxError):
        normalize_region("   ")
    assert known_regions() == ["CA", "NY", "OR", "TX", "WA"]


def test_region_rate_standard_codes():
    assert region_rate("CA") == Decimal("7.25")
    assert region_rate("OR") == Decimal("0")
    with pytest.raises(TaxError):
        region_rate("ZZ")


def test_region_rate_is_case_insensitive():
    assert region_rate("ca") == Decimal("7.25")
    assert region_rate(" Ny ") == Decimal("4.00")


def test_exempt_categories_pay_no_tax():
    assert is_exempt(" food ")
    assert not is_exempt("BOOKS")
    assert rate_for("CA", "Food") == Decimal("0")
    assert line_tax("10.00", "TX", "MEDICINE") == Decimal("0.00")


def test_reduced_rates_override_standard_rate():
    assert rate_for("CA", "books") == Decimal("2.50")
    assert rate_for("NY", "CLOTHING") == Decimal("0")
    assert rate_for("WA", "Clothing") == Decimal("3.25")
    assert rate_for("TX", "CLOTHING") == Decimal("6.25")


def test_line_tax_rounds_half_up():
    assert line_tax("19.99", "CA") == Decimal("1.45")
    assert line_tax("10.00", "TX") == Decimal("0.63")
    with pytest.raises(TaxError):
        line_tax("-1", "TX")
    with pytest.raises(TaxError):
        line_tax(1.5, "TX")


def test_invoice_tax_sums_rounded_lines():
    lines = [
        TaxLine("widget", Decimal("10.00")),
        TaxLine("gadget", Decimal("10.00")),
        TaxLine("snack", Decimal("4.00"), "FOOD"),
    ]
    assert invoice_tax(lines, "TX") == Decimal("1.26")
    assert invoice_tax([], "TX") == Decimal("0")


def test_tax_breakdown_by_category():
    lines = [
        TaxLine("widget", Decimal("10.00"), "general"),
        TaxLine("snack", Decimal("5.00"), "Food"),
        TaxLine("gadget", Decimal("10.00")),
    ]
    breakdown = tax_breakdown(lines, "TX")
    assert list(breakdown) == ["GENERAL", "FOOD"]
    assert breakdown["GENERAL"] == Decimal("1.26")
    assert breakdown["FOOD"] == Decimal("0")


def test_gross_up_and_extract_tax_round_trip():
    assert gross_up("100", "WA") == Decimal("106.50")
    assert extract_tax("107.25", "CA") == Decimal("7.25")
    assert extract_tax("50.00", "OR") == Decimal("0.00")


def test_format_and_describe():
    assert format_rate(Decimal("7.25")) == "7.25%"
    assert format_rate(Decimal("4")) == "4.00%"
    assert describe("CA", "books") == "CA/BOOKS: 2.50%"
    assert describe("TX", "food") == "TX/FOOD: exempt"
