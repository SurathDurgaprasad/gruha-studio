import pytest

from restudio.formatting import (
    format_inr_short, format_inr_full, indian_grouping, sqft_to_sqm, parse_inr_amount,
)


@pytest.mark.parametrize("value,expected", [
    (12_500_000, "₹1.25 Cr"),
    (10_000_000, "₹1 Cr"),
    (8_500_000, "₹85 L"),
    (4_500, "₹4,500"),
    (250_000, "₹2.5 L"),
])
def test_format_inr_short(value, expected):
    assert format_inr_short(value) == expected


def test_indian_grouping():
    assert indian_grouping(12_500_000) == "1,25,00,000"
    assert indian_grouping(4500) == "4,500"
    assert indian_grouping(999) == "999"


def test_format_inr_full():
    assert format_inr_full(12_500_000) == "₹1,25,00,000"


def test_sqft_to_sqm():
    assert sqft_to_sqm(1450) == pytest.approx(134.7, abs=0.05)


@pytest.mark.parametrize("text,expected", [
    ("1.25", "Cr"), ("125", "L"), ("1,25,00,000", None), ("4,500", None),
])
def test_parse_inr_amount_units(text, expected):
    v = parse_inr_amount(text, expected)
    assert v in (12_500_000, 4500)
