"""Amounts are kept as integers in the currency's minor unit (cents, pence, yen)."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

# ISO 4217 exponents for the currencies we settle in.
CURRENCY_EXPONENTS: dict[str, int] = {
    "USD": 2,
    "EUR": 2,
    "GBP": 2,
    "CAD": 2,
    "CHF": 2,
    "JPY": 0,
    "KRW": 0,
}

SUPPORTED_CURRENCIES = frozenset(CURRENCY_EXPONENTS)


class UnsupportedCurrency(ValueError):
    pass


def exponent(currency: str) -> int:
    try:
        return CURRENCY_EXPONENTS[currency]
    except KeyError:
        raise UnsupportedCurrency(currency) from None


def to_minor(amount: str | Decimal, currency: str) -> int:
    """Convert a major-unit decimal ("12.50") into minor units (1250)."""
    try:
        value = Decimal(amount)
    except InvalidOperation:
        raise ValueError(f"not a decimal amount: {amount!r}") from None
    scaled = value.scaleb(exponent(currency))
    return int(scaled.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def to_major(amount_minor: int, currency: str) -> Decimal:
    exp = exponent(currency)
    return Decimal(amount_minor).scaleb(-exp).quantize(Decimal(1).scaleb(-exp))


def format_amount(amount_minor: int, currency: str) -> str:
    """``1250, "USD" -> "12.50"``; ``1500, "JPY" -> "1500"``."""
    return str(to_major(amount_minor, currency))
