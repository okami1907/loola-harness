"""Coupon validation and redemption.

A :class:`Coupon` grants either a percentage or a fixed amount off an order
subtotal. The rules are:

* Codes are case-insensitive and stored upper-case. A code is 3 to 20
  characters of letters, digits and dashes.
* A coupon is valid from ``starts_on`` through ``expires_on``, both
  inclusive: it can still be redeemed on its expiry date and is expired
  from the following day.
* A coupon only applies when the order subtotal is at least
  ``min_subtotal``.
* At most :data:`MAX_STACKED` coupons can be combined on one order, and only
  when every one of them is ``stackable``. Percentage coupons are applied
  before fixed-amount ones, each to the amount left after the previous
  ones, so the total discount never exceeds the subtotal.

Dates are always passed in explicitly; nothing here reads the clock.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from inventory.pricing import PricingError, to_decimal

CENTS = Decimal("0.01")
HUNDRED = Decimal("100")
ZERO = Decimal("0")
MAX_STACKED = 2

PERCENT = "percent"
FIXED = "fixed"
KINDS = (PERCENT, FIXED)

_CODE_RE = re.compile(r"^[A-Z0-9-]{3,20}$")


class CouponError(ValueError):
    """Raised for invalid coupons or coupons that cannot be redeemed."""


@dataclass(frozen=True)
class Coupon:
    """A discount coupon. Build instances with :func:`make_coupon`."""

    code: str
    kind: str
    value: Decimal
    starts_on: date
    expires_on: date
    min_subtotal: Decimal = ZERO
    stackable: bool = False


@dataclass(frozen=True)
class Redemption:
    """Outcome of applying coupons to a subtotal."""

    subtotal: Decimal
    discount: Decimal
    total: Decimal
    applied: tuple[str, ...]


def _round_cents(amount: Decimal) -> Decimal:
    return amount.quantize(CENTS, rounding=ROUND_HALF_UP)


def _amount(value: Decimal | int | str, name: str) -> Decimal:
    try:
        result = to_decimal(value)
    except PricingError as exc:
        raise CouponError(f"invalid {name}: {exc}") from None
    if result < 0:
        raise CouponError(f"{name} must not be negative, got {value!r}")
    return result


def normalize_code(code: str) -> str:
    """Canonical upper-case form of a coupon code; rejects malformed codes."""
    key = code.strip().upper()
    if not _CODE_RE.match(key):
        raise CouponError(f"malformed coupon code {code!r}")
    return key


def make_coupon(
    code: str,
    kind: str,
    value: Decimal | int | str,
    starts_on: date,
    expires_on: date,
    min_subtotal: Decimal | int | str = 0,
    stackable: bool = False,
) -> Coupon:
    """Build a validated :class:`Coupon`."""
    if kind not in KINDS:
        raise CouponError(f"kind must be one of {KINDS}, got {kind!r}")
    amount = _amount(value, "value")
    if amount == 0:
        raise CouponError("coupon value must be positive")
    if kind == PERCENT and amount > HUNDRED:
        raise CouponError(f"percent coupon cannot exceed 100, got {value!r}")
    if expires_on < starts_on:
        raise CouponError("coupon expires before it starts")
    return Coupon(
        code=normalize_code(code),
        kind=kind,
        value=amount,
        starts_on=starts_on,
        expires_on=expires_on,
        min_subtotal=_amount(min_subtotal, "min_subtotal"),
        stackable=stackable,
    )


def is_expired(coupon: Coupon, on_date: date) -> bool:
    """True when ``coupon`` can no longer be redeemed on ``on_date``."""
    return on_date >= coupon.expires_on


def is_active(coupon: Coupon, on_date: date) -> bool:
    """True when ``coupon`` has started and has not expired on ``on_date``."""
    return coupon.starts_on <= on_date and not is_expired(coupon, on_date)


def days_remaining(coupon: Coupon, on_date: date) -> int:
    """Number of days, counting ``on_date``, on which the coupon is redeemable."""
    if is_expired(coupon, on_date):
        return 0
    start = max(on_date, coupon.starts_on)
    return (coupon.expires_on - start).days + 1


def check_redeemable(coupon: Coupon, subtotal: Decimal, on_date: date) -> None:
    """Raise :class:`CouponError` explaining why ``coupon`` cannot be used."""
    if on_date < coupon.starts_on:
        raise CouponError(f"coupon {coupon.code} is not valid until {coupon.starts_on}")
    if is_expired(coupon, on_date):
        raise CouponError(f"coupon {coupon.code} expired on {coupon.expires_on}")
    if subtotal < coupon.min_subtotal:
        raise CouponError(
            f"coupon {coupon.code} requires a subtotal of at least {coupon.min_subtotal}"
        )


def coupon_discount(coupon: Coupon, amount: Decimal) -> Decimal:
    """Discount ``coupon`` grants on ``amount``, never more than ``amount``."""
    if coupon.kind == PERCENT:
        off = _round_cents(amount * coupon.value / HUNDRED)
    else:
        off = coupon.value
    return min(off, amount)


def apply_coupons(
    subtotal: Decimal | int | str, coupons: Sequence[Coupon], on_date: date
) -> Redemption:
    """Apply ``coupons`` to ``subtotal`` on ``on_date``.

    Every coupon is checked against the original subtotal. Percentage
    coupons are applied first, then fixed ones, each to the running amount.
    """
    base = _round_cents(_amount(subtotal, "subtotal"))
    if len(coupons) > MAX_STACKED:
        raise CouponError(f"at most {MAX_STACKED} coupons can be combined")
    codes = [coupon.code for coupon in coupons]
    if len(set(codes)) != len(codes):
        raise CouponError("the same coupon cannot be applied twice")
    if len(coupons) > 1 and not all(coupon.stackable for coupon in coupons):
        raise CouponError("only stackable coupons can be combined")
    for coupon in coupons:
        check_redeemable(coupon, base, on_date)

    ordered = sorted(coupons, key=lambda coupon: coupon.kind != PERCENT)
    remaining = base
    for coupon in ordered:
        remaining -= coupon_discount(coupon, remaining)
    return Redemption(
        subtotal=base,
        discount=base - remaining,
        total=remaining,
        applied=tuple(coupon.code for coupon in ordered),
    )


def find_coupon(catalog: Mapping[str, Coupon], code: str) -> Coupon:
    """Look up a coupon by code (case-insensitive) in a code->coupon mapping."""
    key = normalize_code(code)
    try:
        return catalog[key]
    except KeyError:
        raise CouponError(f"unknown coupon {code!r}") from None
