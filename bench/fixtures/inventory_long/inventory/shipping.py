"""Shipping cost estimation.

A shipment's cost depends on its *billable weight*, the destination *zone*
and the value of the order:

* The billable weight is the larger of the actual weight and the volumetric
  weight (``length * width * height / 5000`` with dimensions in
  centimetres), rounded up to the next half kilogram.
* The base rate comes from :data:`WEIGHT_TIERS`: the first tier whose limit
  is greater than or equal to the billable weight. Parcels heavier than the
  last tier cannot be shipped.
* The zone multiplier scales the base rate.
* Orders whose *net* value (subtotal minus any order-level discount) reaches
  :data:`FREE_SHIPPING_THRESHOLD` ship for free to domestic zones.

Money is :class:`decimal.Decimal` rounded half-up to cents. Delivery
estimates count business days and take the ship date explicitly.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal

from inventory.pricing import PricingError, to_decimal

CENTS = Decimal("0.01")
HALF_KG = Decimal("0.5")
VOLUMETRIC_DIVISOR = Decimal("5000")
FREE_SHIPPING_THRESHOLD = Decimal("75.00")
ZERO = Decimal("0")

# (maximum billable weight in kg, base rate), lightest first.
WEIGHT_TIERS: tuple[tuple[Decimal, Decimal], ...] = (
    (Decimal("0.5"), Decimal("4.50")),
    (Decimal("2"), Decimal("7.90")),
    (Decimal("5"), Decimal("12.50")),
    (Decimal("10"), Decimal("19.00")),
    (Decimal("30"), Decimal("34.00")),
)


class ShippingError(ValueError):
    """Raised for invalid shipping inputs or unshippable parcels."""


@dataclass(frozen=True)
class Zone:
    """A destination zone with its price multiplier and transit time."""

    code: str
    multiplier: Decimal
    transit_days: int
    domestic: bool


ZONES: dict[str, Zone] = {
    "LOCAL": Zone("LOCAL", Decimal("1.00"), 1, True),
    "NATIONAL": Zone("NATIONAL", Decimal("1.25"), 3, True),
    "EU": Zone("EU", Decimal("1.80"), 5, False),
    "WORLD": Zone("WORLD", Decimal("2.60"), 9, False),
}


@dataclass(frozen=True)
class Parcel:
    """Physical parcel: weight in kilograms, dimensions in centimetres."""

    weight_kg: Decimal
    length_cm: Decimal = ZERO
    width_cm: Decimal = ZERO
    height_cm: Decimal = ZERO


@dataclass(frozen=True)
class Quote:
    """Result of :func:`quote`."""

    zone: str
    billable_weight: Decimal
    base_rate: Decimal
    net_subtotal: Decimal
    cost: Decimal
    free: bool


def _round_cents(amount: Decimal) -> Decimal:
    return amount.quantize(CENTS, rounding=ROUND_HALF_UP)


def _amount(value: Decimal | int | str, name: str) -> Decimal:
    """Convert ``value`` to a non-negative Decimal, raising ShippingError."""
    try:
        result = to_decimal(value)
    except PricingError as exc:
        raise ShippingError(f"invalid {name}: {exc}") from None
    if result < 0:
        raise ShippingError(f"{name} must not be negative, got {value!r}")
    return result


def get_zone(code: str) -> Zone:
    """Look up a zone by code, ignoring case and surrounding whitespace."""
    key = code.strip().upper()
    try:
        return ZONES[key]
    except KeyError:
        raise ShippingError(f"unknown shipping zone {code!r}") from None


def make_parcel(
    weight_kg: Decimal | int | str,
    length_cm: Decimal | int | str = 0,
    width_cm: Decimal | int | str = 0,
    height_cm: Decimal | int | str = 0,
) -> Parcel:
    """Build a validated :class:`Parcel`; the weight must be positive."""
    weight = _amount(weight_kg, "weight")
    if weight == 0:
        raise ShippingError("weight must be positive")
    return Parcel(
        weight_kg=weight,
        length_cm=_amount(length_cm, "length"),
        width_cm=_amount(width_cm, "width"),
        height_cm=_amount(height_cm, "height"),
    )


def volumetric_weight(parcel: Parcel) -> Decimal:
    """Dimensional weight in kg; zero when any dimension is unknown (zero)."""
    volume = parcel.length_cm * parcel.width_cm * parcel.height_cm
    return volume / VOLUMETRIC_DIVISOR


def round_up_half_kg(weight: Decimal) -> Decimal:
    """Round ``weight`` up to the next multiple of 0.5 kg."""
    steps = (weight / HALF_KG).to_integral_value(rounding=ROUND_CEILING)
    return steps * HALF_KG


def billable_weight(parcel: Parcel) -> Decimal:
    """Larger of actual and volumetric weight, rounded up to 0.5 kg."""
    return round_up_half_kg(max(parcel.weight_kg, volumetric_weight(parcel)))


def base_rate(weight: Decimal) -> Decimal:
    """Base rate for a billable ``weight`` according to :data:`WEIGHT_TIERS`."""
    for limit, rate in WEIGHT_TIERS:
        if weight <= limit:
            return rate
    raise ShippingError(f"parcel too heavy: {weight} kg exceeds {WEIGHT_TIERS[-1][0]} kg")


def qualifies_for_free_shipping(amount: Decimal, zone: Zone) -> bool:
    """True when ``amount`` reaches the free-shipping threshold for ``zone``."""
    return zone.domestic and amount >= FREE_SHIPPING_THRESHOLD


def quote(
    parcel: Parcel,
    zone_code: str,
    subtotal: Decimal | int | str,
    order_discount: Decimal | int | str = 0,
) -> Quote:
    """Price shipping for ``parcel`` to ``zone_code``.

    ``subtotal`` is the order value before ``order_discount``; free shipping
    is decided on the net value after the discount.
    """
    zone = get_zone(zone_code)
    gross = _amount(subtotal, "subtotal")
    discount = _amount(order_discount, "order discount")
    net = max(ZERO, gross - discount)
    weight = billable_weight(parcel)
    rate = base_rate(weight)
    free = qualifies_for_free_shipping(gross, zone)
    cost = ZERO if free else rate * zone.multiplier
    return Quote(
        zone=zone.code,
        billable_weight=weight,
        base_rate=rate,
        net_subtotal=_round_cents(net),
        cost=_round_cents(cost),
        free=free,
    )


def total_cost(quotes: Iterable[Quote]) -> Decimal:
    """Combined cost of several quotes (e.g. a split shipment)."""
    return _round_cents(sum((q.cost for q in quotes), ZERO))


def add_business_days(start: date, days: int) -> date:
    """Return the date ``days`` business days after ``start``.

    Saturdays and Sundays are skipped. ``days`` must not be negative;
    zero returns ``start`` unchanged even if it falls on a weekend.
    """
    if days < 0:
        raise ShippingError(f"days must not be negative, got {days}")
    current = start
    remaining = days
    while remaining > 0:
        current += timedelta(days=1)
        if current.weekday() < 5:
            remaining -= 1
    return current


def estimate_delivery(ship_date: date, zone_code: str) -> date:
    """Expected delivery date for a parcel shipped on ``ship_date``."""
    return add_business_days(ship_date, get_zone(zone_code).transit_days)


def format_quote(q: Quote, currency: str = "USD") -> str:
    """One-line summary, e.g. ``"NATIONAL 2.5 kg: USD 15.63"``."""
    price = "free" if q.free else f"{currency} {q.cost:,.2f}"
    return f"{q.zone} {q.billable_weight} kg: {price}"
