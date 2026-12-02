from decimal import Decimal

import pytest

from inventory.pricing import (
    PricingError,
    apply_fixed_discount,
    apply_percentage_discount,
    bulk_discount_percent,
    format_money,
    format_percent,
    line_total,
    price_with_tax,
    quantize_cents,
    split_evenly,
    tax_amount,
    to_decimal,
)


def test_to_decimal_rejects_floats_and_bools():
    assert to_decimal("9.99") == Decimal("9.99")
    assert to_decimal(3) == Decimal(3)
    with pytest.raises(PricingError):
        to_decimal(9.99)
    with pytest.raises(PricingError):
        to_decimal(True)


def test_quantize_cents_truncates_extra_digits():
    assert quantize_cents(Decimal("1.234")) == Decimal("1.23")
    assert quantize_cents(Decimal("1.236")) == Decimal("1.24")


def test_quantize_cents_rounds_half_up():
    assert quantize_cents(Decimal("0.125")) == Decimal("0.13")
    assert quantize_cents(Decimal("2.345")) == Decimal("2.35")


def test_percentage_discount_basic():
    assert apply_percentage_discount("100", 10) == Decimal("90.00")
    assert apply_percentage_discount("19.99", 0) == Decimal("19.99")
    assert apply_percentage_discount("19.99", 100) == Decimal("0.00")


def test_percentage_discount_rounds_half_up_to_cents():
    # 1.25 * 0.9 = 1.125 -> 1.13
    assert apply_percentage_discount("1.25", 10) == Decimal("1.13")


@pytest.mark.parametrize("percent", [-1, 101, "150"])
def test_percent_out_of_range_is_rejected(percent):
    with pytest.raises(PricingError):
        apply_percentage_discount("10.00", percent)


def test_fixed_discount_never_goes_negative():
    assert apply_fixed_discount("10.00", "2.50") == Decimal("7.50")
    assert apply_fixed_discount("1.00", "5.00") == Decimal("0.00")
    with pytest.raises(PricingError):
        apply_fixed_discount("1.00", "-1")


def test_bulk_discount_tiers_and_line_total():
    assert bulk_discount_percent(9) == Decimal("0")
    assert bulk_discount_percent(10) == Decimal("2")
    assert bulk_discount_percent(50) == Decimal("5")
    assert bulk_discount_percent(250) == Decimal("10")
    assert line_total("2.00", 50) == Decimal("95.00")
    assert line_total("1.00", 10, extra_percent=3) == Decimal("9.50")


def test_tax_and_price_with_tax():
    assert tax_amount("19.99", "8.25") == Decimal("1.65")
    assert price_with_tax("19.99", "8.25") == Decimal("21.64")


def test_split_evenly_distributes_remainder():
    assert split_evenly("10.00", 3) == [
        Decimal("3.34"),
        Decimal("3.33"),
        Decimal("3.33"),
    ]
    assert sum(split_evenly("0.05", 2)) == Decimal("0.05")
    with pytest.raises(PricingError):
        split_evenly("1.00", 0)


def test_formatting():
    assert format_money("1234.5") == "USD 1,234.50"
    assert format_money("-3", currency="EUR") == "-EUR 3.00"
    assert format_percent("12.25") == "12.3%"
