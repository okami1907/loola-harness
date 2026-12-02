"""Parsing of plain-text order files.

An order file contains one order line per row in the form::

    SKU, QUANTITY, UNIT_PRICE

Blank lines and lines starting with ``#`` are ignored. Inline comments
introduced by ``#`` are removed before parsing. Fields are separated by
commas and may be surrounded by any amount of whitespace, so
``" SKU-1 , 3 , 9.99 "`` and ``"SKU-1,3,9.99"`` describe the same line.

SKUs are case-insensitive and normalized to upper case. Quantities are
positive whole numbers; unit prices are non-negative decimals with at most
two fractional digits.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

COMMENT_CHAR = "#"
FIELD_SEPARATOR = ","
EXPECTED_FIELDS = 3
MAX_QUANTITY = 10_000
MAX_PRICE_DECIMALS = 2
SKU_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9-]{0,31}$")


class ParseError(ValueError):
    """Raised when an order line cannot be parsed."""

    def __init__(self, message: str, line_no: int | None = None) -> None:
        self.line_no = line_no
        self.reason = message
        prefix = f"line {line_no}: " if line_no is not None else ""
        super().__init__(prefix + message)

    def with_line(self, line_no: int) -> ParseError:
        """Return a copy of this error annotated with a line number."""
        return ParseError(self.reason, line_no)


@dataclass(frozen=True)
class OrderLine:
    """A single parsed order line."""

    sku: str
    quantity: int
    unit_price: Decimal

    @property
    def subtotal(self) -> Decimal:
        return self.unit_price * self.quantity


def strip_comment(line: str) -> str:
    """Remove an inline ``#`` comment from a line, if present."""
    index = line.find(COMMENT_CHAR)
    if index == -1:
        return line
    return line[:index]


def is_blank(line: str) -> bool:
    """Return True for lines that contain nothing but whitespace or a comment."""
    return not strip_comment(line).strip()


def split_fields(line: str, sep: str = FIELD_SEPARATOR) -> list[str]:
    """Split ``line`` on ``sep`` and trim surrounding whitespace from each field."""
    return [part.lstrip() for part in line.split(sep)]


def normalize_sku(raw: str) -> str:
    """Upper-case a SKU and validate its format."""
    sku = raw.upper()
    if not SKU_PATTERN.match(sku):
        raise ParseError(f"invalid SKU {raw!r}")
    return sku


def parse_quantity(raw: str) -> int:
    """Parse a strictly positive integer quantity."""
    if not raw.isdigit():
        raise ParseError(f"invalid quantity {raw!r}")
    quantity = int(raw)
    if quantity <= 0:
        raise ParseError(f"quantity must be positive, got {quantity}")
    if quantity > MAX_QUANTITY:
        raise ParseError(f"quantity {quantity} exceeds limit of {MAX_QUANTITY}")
    return quantity


def parse_price(raw: str) -> Decimal:
    """Parse a non-negative price with at most two decimal places."""
    try:
        price = Decimal(raw)
    except InvalidOperation:
        raise ParseError(f"invalid price {raw!r}") from None
    if not price.is_finite():
        raise ParseError(f"invalid price {raw!r}")
    if price < 0:
        raise ParseError(f"price must not be negative, got {raw!r}")
    exponent = price.as_tuple().exponent
    if isinstance(exponent, int) and exponent < -MAX_PRICE_DECIMALS:
        raise ParseError(f"price {raw!r} has more than {MAX_PRICE_DECIMALS} decimals")
    return price


def parse_order_line(line: str, line_no: int | None = None) -> OrderLine:
    """Parse a single ``SKU, QUANTITY, UNIT_PRICE`` line."""
    content = strip_comment(line)
    fields = split_fields(content)
    if len(fields) != EXPECTED_FIELDS:
        raise ParseError(
            f"expected {EXPECTED_FIELDS} fields, got {len(fields)}", line_no
        )
    sku_raw, quantity_raw, price_raw = fields
    try:
        return OrderLine(
            sku=normalize_sku(sku_raw),
            quantity=parse_quantity(quantity_raw),
            unit_price=parse_price(price_raw),
        )
    except ParseError as exc:
        if line_no is None:
            raise
        raise exc.with_line(line_no) from None


def iter_order_lines(lines: Iterable[str]) -> Iterator[OrderLine]:
    """Yield parsed order lines, skipping blanks and comments.

    Line numbers in errors are 1-based and count every input line,
    including the skipped ones.
    """
    for line_no, line in enumerate(lines, start=1):
        if is_blank(line):
            continue
        yield parse_order_line(line, line_no)


def parse_order_lines(lines: Iterable[str]) -> list[OrderLine]:
    """Parse an iterable of raw lines into a list of order lines."""
    return list(iter_order_lines(lines))


def parse_order_text(text: str) -> list[OrderLine]:
    """Parse the full text of an order file."""
    return parse_order_lines(text.splitlines())


def merge_duplicate_lines(lines: Iterable[OrderLine]) -> list[OrderLine]:
    """Combine lines that share a SKU and unit price, preserving first-seen order."""
    merged: dict[tuple[str, Decimal], int] = {}
    for line in lines:
        key = (line.sku, line.unit_price)
        merged[key] = merged.get(key, 0) + line.quantity
    return [
        OrderLine(sku=sku, quantity=quantity, unit_price=price)
        for (sku, price), quantity in merged.items()
    ]


def format_order_line(line: OrderLine) -> str:
    """Render an order line back to its canonical text form."""
    return f"{line.sku},{line.quantity},{line.unit_price}"
