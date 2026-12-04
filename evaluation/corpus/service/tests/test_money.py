from decimal import Decimal

import pytest

from payhook import money


@pytest.mark.parametrize(
    ("amount", "currency", "expected"),
    [
        ("12.50", "USD", 1250),
        ("1500", "JPY", 1500),
        ("1500.00", "JPY", 1500),
        (Decimal("19.99"), "CAD", 1999),
    ],
)
def test_to_minor(amount, currency, expected):
    assert money.to_minor(amount, currency) == expected


def test_to_minor_rounds_half_up():
    assert money.to_minor("0.005", "USD") == 1


def test_to_minor_rejects_garbage():
    with pytest.raises(ValueError):
        money.to_minor("twelve", "USD")


def test_unknown_currency():
    with pytest.raises(money.UnsupportedCurrency):
        money.to_minor("1.00", "XYZ")


@pytest.mark.parametrize(
    ("minor", "currency", "expected"),
    [
        (1250, "USD", "12.50"),
        (5, "EUR", "0.05"),
        (1500, "JPY", "1500"),
        (-250, "USD", "-2.50"),
    ],
)
def test_format_amount(minor, currency, expected):
    assert money.format_amount(minor, currency) == expected


def test_to_major_round_trip():
    for minor in (0, 1, 99, 100, 123456):
        assert money.to_minor(money.to_major(minor, "USD"), "USD") == minor


def test_exponent_table_covers_supported_currencies():
    assert money.SUPPORTED_CURRENCIES == set(money.CURRENCY_EXPONENTS)
    assert money.exponent("JPY") == 0
    assert money.exponent("USD") == 2
