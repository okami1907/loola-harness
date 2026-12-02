"""Price calculations: discounts, tax and money formatting.

All arithmetic uses :class:`decimal.Decimal`. Every monetary result returned
by this module is rounded to whole cents using commercial rounding
(``ROUND_HALF_UP``): an amount exactly halfway between two cents always
rounds away from zero, e.g. ``0.125 -> 0.13``.

Percentages are expressed on a 0-100 scale, so ``10`` means ten percent.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

CENTS = Decimal("0.01")
ONE_DECIMAL = Decimal("0.1")
HUNDRED = Decimal("100")
ZERO = Decimal("0")

# Quantity thresholds and the percentage discount they unlock, highest first.
BULK_TIERS: tuple[tuple[int, Decimal], ...] = (
    (100, Decimal("10")),
    (50, Decimal("5")),
    (10, Decimal("2")),
)


class PricingError(ValueError):
    """Raised for invalid pricing inputs."""


def to_decimal(value: Decimal | int | str) -> Decimal:
    """Convert a value to Decimal, rejecting floats and booleans.

    Floats are rejected because they cannot represent most cent amounts
    exactly; pass a string such as ``"9.99"`` instead.
    """
    if isinstance(value, bool) or isinstance(value, float):
        raise PricingError(f"unsupported amount type: {type(value).__name__}")
    if isinstance(value, Decimal):
        result = value
    elif isinstance(value, (int, str)):
        try:
            result = Decimal(value)
        except ArithmeticError:
            raise PricingError(f"invalid amount {value!r}") from None
    else:
        raise PricingError(f"unsupported amount type: {type(value).__name__}")
    if not result.is_finite():
        raise PricingError(f"amount must be finite, got {value!r}")
    return result


def quantize_cents(amount: Decimal) -> Decimal:
    """Round an amount to whole cents."""
    return amount.quantize(CENTS)


def validate_percent(percent: Decimal | int | str) -> Decimal:
    """Return ``percent`` as a Decimal, ensuring it lies within 0..100."""
    value = to_decimal(percent)
    if value < 0 or value > HUNDRED:
        raise PricingError(f"percent must be between 0 and 100, got {percent!r}")
    return value


def apply_percentage_discount(
    amount: Decimal | int | str, percent: Decimal | int | str
) -> Decimal:
    """Reduce ``amount`` by ``percent`` percent and round to cents."""
    value = to_decimal(amount)
    rate = validate_percent(percent) / HUNDRED
    return quantize_cents(value * (1 - rate))


def apply_fixed_discount(
    amount: Decimal | int | str, discount: Decimal | int | str
) -> Decimal:
    """Subtract a fixed discount, never going below zero."""
    value = to_decimal(amount)
    off = to_decimal(discount)
    if off < 0:
        raise PricingError(f"discount must not be negative, got {discount!r}")
    return quantize_cents(max(ZERO, value - off))


def bulk_discount_percent(quantity: int) -> Decimal:
    """Return the bulk discount percentage unlocked by ``quantity`` units."""
    if quantity < 0:
        raise PricingError(f"quantity must not be negative, got {quantity}")
    for threshold, percent in BULK_TIERS:
        if quantity >= threshold:
            return percent
    return ZERO


def line_total(
    unit_price: Decimal | int | str,
    quantity: int,
    extra_percent: Decimal | int | str = 0,
) -> Decimal:
    """Total for ``quantity`` units including bulk and extra percentage discounts.

    The bulk discount and the extra discount are added together and applied
    once, capped at 100 percent.
    """
    price = to_decimal(unit_price)
    gross = price * quantity
    percent = bulk_discount_percent(quantity) + validate_percent(extra_percent)
    return apply_percentage_discount(gross, min(percent, HUNDRED))


def tax_amount(amount: Decimal | int | str, rate_percent: Decimal | int | str) -> Decimal:
    """Tax due on ``amount`` at ``rate_percent``, rounded to cents."""
    value = to_decimal(amount)
    rate = validate_percent(rate_percent) / HUNDRED
    return quantize_cents(value * rate)


def price_with_tax(amount: Decimal | int | str, rate_percent: Decimal | int | str) -> Decimal:
    """Return ``amount`` plus tax, rounded to cents."""
    value = quantize_cents(to_decimal(amount))
    return value + tax_amount(value, rate_percent)


def split_evenly(amount: Decimal | int | str, parts: int) -> list[Decimal]:
    """Split an amount into ``parts`` cent amounts that sum to the original.

    Leftover cents are distributed one at a time to the first shares.
    """
    if parts <= 0:
        raise PricingError(f"parts must be positive, got {parts}")
    total_cents = int(quantize_cents(to_decimal(amount)) / CENTS)
    base, remainder = divmod(total_cents, parts)
    shares = [base + (1 if index < remainder else 0) for index in range(parts)]
    return [Decimal(share) * CENTS for share in shares]


def format_percent(percent: Decimal | int | str) -> str:
    """Format a percentage with one decimal place, e.g. ``"12.5%"``."""
    value = to_decimal(percent).quantize(ONE_DECIMAL, rounding=ROUND_HALF_UP)
    return f"{value}%"


def format_money(amount: Decimal | int | str, currency: str = "USD") -> str:
    """Format an amount as ``"USD 1,234.50"``; negatives get a leading minus."""
    value = quantize_cents(to_decimal(amount))
    sign = "-" if value < 0 else ""
    return f"{sign}{currency} {abs(value):,.2f}"
