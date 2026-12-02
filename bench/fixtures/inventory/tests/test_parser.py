from decimal import Decimal

import pytest

from inventory.parser import (
    OrderLine,
    ParseError,
    format_order_line,
    is_blank,
    merge_duplicate_lines,
    parse_order_line,
    parse_order_text,
    strip_comment,
)


def test_strip_comment_removes_inline_comment():
    assert strip_comment("SKU-1,1,2.00 # promo") == "SKU-1,1,2.00 "
    assert strip_comment("no comment here") == "no comment here"


def test_is_blank_handles_whitespace_and_comments():
    assert is_blank("")
    assert is_blank("   \t")
    assert is_blank("# just a comment")
    assert not is_blank("SKU-1,1,1.00")


def test_parse_compact_line():
    line = parse_order_line("SKU-1,3,9.99")
    assert line == OrderLine(sku="SKU-1", quantity=3, unit_price=Decimal("9.99"))


def test_parse_line_with_surrounding_whitespace():
    line = parse_order_line(" SKU-1 , 3 , 9.99 ")
    assert line == OrderLine(sku="SKU-1", quantity=3, unit_price=Decimal("9.99"))


def test_sku_is_normalized_to_upper_case():
    assert parse_order_line("abc-9,1,1.00").sku == "ABC-9"


@pytest.mark.parametrize("quantity", ["0", "x", "2.5", "-1", "10001"])
def test_invalid_quantity_is_rejected(quantity):
    with pytest.raises(ParseError):
        parse_order_line(f"SKU-1,{quantity},1.00")


@pytest.mark.parametrize("price", ["1.999", "abc", "-1.00", "NaN"])
def test_invalid_price_is_rejected(price):
    with pytest.raises(ParseError):
        parse_order_line(f"SKU-1,1,{price}")


def test_wrong_field_count_is_rejected():
    with pytest.raises(ParseError, match="expected 3 fields, got 2"):
        parse_order_line("SKU-1,1")


def test_parse_order_text_skips_blanks_and_reports_line_numbers():
    text = "# header\nA-1,2,1.50\n\nB-2,1,0.99 # sale\n"
    assert parse_order_text(text) == [
        OrderLine("A-1", 2, Decimal("1.50")),
        OrderLine("B-2", 1, Decimal("0.99")),
    ]
    with pytest.raises(ParseError) as excinfo:
        parse_order_text("A-1,2,1.50\n\nB-2,zero,0.99")
    assert excinfo.value.line_no == 3
    assert str(excinfo.value).startswith("line 3: ")


def test_merge_duplicate_lines_and_format():
    lines = [
        OrderLine("A-1", 2, Decimal("1.50")),
        OrderLine("B-2", 1, Decimal("3.00")),
        OrderLine("A-1", 3, Decimal("1.50")),
        OrderLine("A-1", 1, Decimal("1.40")),
    ]
    merged = merge_duplicate_lines(lines)
    assert merged == [
        OrderLine("A-1", 5, Decimal("1.50")),
        OrderLine("B-2", 1, Decimal("3.00")),
        OrderLine("A-1", 1, Decimal("1.40")),
    ]
    assert format_order_line(merged[0]) == "A-1,5,1.50"
