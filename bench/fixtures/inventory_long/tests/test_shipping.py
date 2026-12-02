from datetime import date
from decimal import Decimal

import pytest

from inventory.shipping import (
    ShippingError,
    add_business_days,
    base_rate,
    billable_weight,
    estimate_delivery,
    format_quote,
    get_zone,
    make_parcel,
    quote,
    round_up_half_kg,
    total_cost,
    volumetric_weight,
)


def test_get_zone_ignores_case_and_whitespace():
    assert get_zone(" national ").code == "NATIONAL"
    assert get_zone("Eu").domestic is False
    with pytest.raises(ShippingError):
        get_zone("MARS")


def test_make_parcel_validates_inputs():
    parcel = make_parcel("1.2", 10, "20", 5)
    assert parcel.weight_kg == Decimal("1.2")
    assert parcel.width_cm == Decimal("20")
    with pytest.raises(ShippingError):
        make_parcel("0")
    with pytest.raises(ShippingError):
        make_parcel("1", length_cm="-3")
    with pytest.raises(ShippingError):
        make_parcel(1.5)


def test_round_up_half_kg():
    assert round_up_half_kg(Decimal("0.1")) == Decimal("0.5")
    assert round_up_half_kg(Decimal("0.5")) == Decimal("0.5")
    assert round_up_half_kg(Decimal("2.01")) == Decimal("2.5")
    assert round_up_half_kg(Decimal("3")) == Decimal("3")


def test_billable_weight_uses_volumetric_weight_when_larger():
    bulky = make_parcel("1", 40, 30, 20)
    assert volumetric_weight(bulky) == Decimal("4.8")
    assert billable_weight(bulky) == Decimal("5")
    assert billable_weight(make_parcel("1.2")) == Decimal("1.5")


def test_base_rate_tier_limits_are_inclusive():
    assert base_rate(Decimal("0.5")) == Decimal("4.50")
    assert base_rate(Decimal("2")) == Decimal("7.90")
    assert base_rate(Decimal("2.5")) == Decimal("12.50")
    assert base_rate(Decimal("30")) == Decimal("34.00")
    with pytest.raises(ShippingError):
        base_rate(Decimal("30.5"))


def test_quote_applies_zone_multiplier_and_rounds():
    q = quote(make_parcel("1.2"), "national", "40.00")
    assert q.billable_weight == Decimal("1.5")
    assert q.base_rate == Decimal("7.90")
    assert q.cost == Decimal("9.88")
    assert q.free is False


def test_free_shipping_for_domestic_orders_over_threshold():
    q = quote(make_parcel("1"), "LOCAL", "75.00")
    assert q.free is True
    assert q.cost == Decimal("0.00")
    abroad = quote(make_parcel("3"), "EU", "200")
    assert abroad.free is False
    assert abroad.cost == Decimal("22.50")


def test_free_shipping_threshold_uses_net_subtotal():
    q = quote(make_parcel("1"), "NATIONAL", "80.00", order_discount="10.00")
    assert q.net_subtotal == Decimal("70.00")
    assert q.free is False
    assert q.cost == Decimal("9.88")
    assert quote(make_parcel("1"), "NATIONAL", "100", order_discount="20").free is True


def test_total_cost_sums_quotes():
    quotes = [
        quote(make_parcel("1.2"), "NATIONAL", "10"),
        quote(make_parcel("0.3"), "LOCAL", "10"),
    ]
    assert total_cost(quotes) == Decimal("14.38")
    assert total_cost([]) == Decimal("0.00")


def test_business_days_skip_weekends():
    friday = date(2026, 12, 4)
    assert add_business_days(friday, 1) == date(2026, 12, 7)
    assert add_business_days(friday, 0) == friday
    assert estimate_delivery(friday, "NATIONAL") == date(2026, 12, 9)
    with pytest.raises(ShippingError):
        add_business_days(friday, -1)


def test_format_quote():
    assert format_quote(quote(make_parcel("1.2"), "NATIONAL", "10")) == (
        "NATIONAL 1.5 kg: USD 9.88"
    )
    assert format_quote(quote(make_parcel("1"), "LOCAL", "90")) == "LOCAL 1.0 kg: free"
