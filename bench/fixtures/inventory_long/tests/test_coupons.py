from datetime import date
from decimal import Decimal

import pytest

from inventory.coupons import (
    FIXED,
    PERCENT,
    CouponError,
    apply_coupons,
    coupon_discount,
    days_remaining,
    find_coupon,
    is_active,
    is_expired,
    make_coupon,
    normalize_code,
)

START = date(2026, 11, 1)
END = date(2026, 11, 30)
MID = date(2026, 11, 15)


def coupon(code="SAVE10", kind=PERCENT, value="10", **kwargs):
    return make_coupon(code, kind, value, START, END, **kwargs)


def test_normalize_code():
    assert normalize_code(" save10 ") == "SAVE10"
    assert normalize_code("Black-Friday") == "BLACK-FRIDAY"
    for bad in ["ab", "bad code!", "x" * 21]:
        with pytest.raises(CouponError):
            normalize_code(bad)


def test_make_coupon_validation():
    assert coupon().value == Decimal("10")
    with pytest.raises(CouponError):
        coupon(kind="bogus")
    with pytest.raises(CouponError):
        coupon(value="150")
    with pytest.raises(CouponError):
        coupon(kind=FIXED, value="0")
    with pytest.raises(CouponError):
        make_coupon("LATE", PERCENT, "5", END, START)


def test_coupon_discount_amounts():
    assert coupon_discount(coupon(), Decimal("19.99")) == Decimal("2.00")
    assert coupon_discount(coupon(kind=FIXED, value="25"), Decimal("20.00")) == Decimal(
        "20.00"
    )


def test_apply_single_percent_coupon():
    result = apply_coupons("19.99", [coupon()], MID)
    assert result.discount == Decimal("2.00")
    assert result.total == Decimal("17.99")
    assert result.applied == ("SAVE10",)


def test_coupon_is_valid_on_its_expiry_date():
    c = coupon()
    assert not is_expired(c, END)
    assert is_active(c, END)
    assert days_remaining(c, END) == 1
    assert apply_coupons("50.00", [c], END).total == Decimal("45.00")


def test_coupon_expires_the_day_after():
    c = coupon()
    after = date(2026, 12, 1)
    assert is_expired(c, after)
    assert days_remaining(c, after) == 0
    with pytest.raises(CouponError):
        apply_coupons("50.00", [c], after)


def test_coupon_not_yet_started():
    c = coupon()
    early = date(2026, 10, 25)
    assert not is_active(c, early)
    assert days_remaining(c, early) == 30
    assert days_remaining(c, MID) == 16
    with pytest.raises(CouponError):
        apply_coupons("50.00", [c], early)


def test_minimum_subtotal():
    c = coupon(min_subtotal="50")
    with pytest.raises(CouponError):
        apply_coupons("49.99", [c], MID)
    assert apply_coupons("50.00", [c], MID).total == Decimal("45.00")


def test_stacking_applies_percent_before_fixed():
    fixed = coupon("FIVEOFF", FIXED, "5", stackable=True)
    pct = coupon("PCT10", PERCENT, "10", stackable=True)
    result = apply_coupons("100", [fixed, pct], MID)
    assert result.applied == ("PCT10", "FIVEOFF")
    assert result.discount == Decimal("15.00")
    assert result.total == Decimal("85.00")


def test_stacking_rules():
    a = coupon("AAA", stackable=True)
    b = coupon("BBB", FIXED, "1", stackable=True)
    c = coupon("CCC", FIXED, "2", stackable=True)
    with pytest.raises(CouponError):
        apply_coupons("100", [a, b, c], MID)
    with pytest.raises(CouponError):
        apply_coupons("100", [a, a], MID)
    with pytest.raises(CouponError):
        apply_coupons("100", [a, coupon("SOLO", FIXED, "3")], MID)


def test_find_coupon_is_case_insensitive():
    c = coupon()
    catalog = {c.code: c}
    assert find_coupon(catalog, "save10") is c
    with pytest.raises(CouponError):
        find_coupon(catalog, "NOPE1")
