"""Sales tax by region and product category.

Rates are looked up by region code. Region codes are matched
case-insensitively and surrounding whitespace is ignored, so ``" ca "``,
``"CA"`` and ``"Ca"`` all refer to the same region. Category names follow
the same rule.

Categories listed in :data:`EXEMPT_CATEGORIES` are never taxed. Some
region/category pairs have a reduced rate (:data:`REDUCED_RATES`); every
other category pays the region's standard rate.

Tax is computed per line and rounded half-up to whole cents, then summed,
so an invoice's tax total always equals the sum of its printed lines.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from inventory.pricing import PricingError, to_decimal

CENTS = Decimal("0.01")
HUNDRED = Decimal("100")
ZERO = Decimal("0")

# Standard rate per region, as a percentage.
REGION_RATES: dict[str, Decimal] = {
    "CA": Decimal("7.25"),
    "NY": Decimal("4.00"),
    "OR": Decimal("0.00"),
    "TX": Decimal("6.25"),
    "WA": Decimal("6.50"),
}

# Reduced rate for specific (region, category) pairs, as a percentage.
REDUCED_RATES: dict[tuple[str, str], Decimal] = {
    ("CA", "BOOKS"): Decimal("2.50"),
    ("NY", "CLOTHING"): Decimal("0.00"),
    ("WA", "CLOTHING"): Decimal("3.25"),
}

EXEMPT_CATEGORIES: frozenset[str] = frozenset({"FOOD", "MEDICINE"})

DEFAULT_CATEGORY = "GENERAL"


class TaxError(ValueError):
    """Raised for unknown regions or invalid amounts."""


@dataclass(frozen=True)
class TaxLine:
    """A taxable invoice line."""

    description: str
    amount: Decimal
    category: str = DEFAULT_CATEGORY


def _round_cents(amount: Decimal) -> Decimal:
    return amount.quantize(CENTS, rounding=ROUND_HALF_UP)


def _amount(value: Decimal | int | str) -> Decimal:
    try:
        return to_decimal(value)
    except PricingError as exc:
        raise TaxError(str(exc)) from None


def normalize_region(region: str) -> str:
    """Canonical form of a region code: stripped and upper-case."""
    key = region.strip().upper()
    if not key:
        raise TaxError("region code must not be empty")
    return key


def normalize_category(category: str) -> str:
    """Canonical form of a category name; blank means the default category."""
    key = category.strip().upper()
    return key or DEFAULT_CATEGORY


def known_regions() -> list[str]:
    """All supported region codes, sorted."""
    return sorted(REGION_RATES)


def region_rate(region: str) -> Decimal:
    """Standard tax rate (percent) for ``region``."""
    key = region.strip()
    try:
        return REGION_RATES[key]
    except KeyError:
        raise TaxError(f"unknown tax region {region!r}") from None


def is_exempt(category: str) -> bool:
    """True when ``category`` is exempt from tax everywhere."""
    return normalize_category(category) in EXEMPT_CATEGORIES


def rate_for(region: str, category: str = DEFAULT_CATEGORY) -> Decimal:
    """Effective rate (percent) for ``category`` sold in ``region``."""
    if is_exempt(category):
        return ZERO
    reduced = REDUCED_RATES.get((normalize_region(region), normalize_category(category)))
    if reduced is not None:
        return reduced
    return region_rate(region)


def line_tax(
    amount: Decimal | int | str, region: str, category: str = DEFAULT_CATEGORY
) -> Decimal:
    """Tax due on a single line, rounded half-up to cents."""
    value = _amount(amount)
    if value < 0:
        raise TaxError(f"amount must not be negative, got {amount!r}")
    return _round_cents(value * rate_for(region, category) / HUNDRED)


def invoice_tax(lines: Iterable[TaxLine], region: str) -> Decimal:
    """Total tax for an invoice: the sum of the rounded per-line taxes."""
    return sum((line_tax(line.amount, region, line.category) for line in lines), ZERO)


def tax_breakdown(lines: Iterable[TaxLine], region: str) -> dict[str, Decimal]:
    """Tax per category, in order of first appearance.

    Exempt categories are included with a zero amount so that every
    category on the invoice is listed.
    """
    result: dict[str, Decimal] = {}
    for line in lines:
        category = normalize_category(line.category)
        tax = line_tax(line.amount, region, category)
        result[category] = result.get(category, ZERO) + tax
    return result


def gross_up(
    amount: Decimal | int | str, region: str, category: str = DEFAULT_CATEGORY
) -> Decimal:
    """Return ``amount`` plus the tax due on it."""
    value = _round_cents(_amount(amount))
    return value + line_tax(value, region, category)


def extract_tax(
    gross: Decimal | int | str, region: str, category: str = DEFAULT_CATEGORY
) -> Decimal:
    """Tax contained in a tax-inclusive price ``gross``, rounded to cents.

    For a rate ``r`` the net price is ``gross / (1 + r)``; the tax is the
    difference between the two.
    """
    value = _amount(gross)
    rate = rate_for(region, category) / HUNDRED
    net = value / (1 + rate)
    return _round_cents(value - net)


def format_rate(rate: Decimal) -> str:
    """Format a rate with two decimals, e.g. ``"7.25%"``."""
    return f"{_round_cents(rate)}%"


def describe(region: str, category: str = DEFAULT_CATEGORY) -> str:
    """Human-readable rate description, e.g. ``"CA/BOOKS: 2.50%"``."""
    key = normalize_region(region)
    cat = normalize_category(category)
    if cat in EXEMPT_CATEGORIES:
        return f"{key}/{cat}: exempt"
    return f"{key}/{cat}: {format_rate(rate_for(key, cat))}"
