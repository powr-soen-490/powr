# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Which time zones, currency codes and phone numbers are valid (issue #205)."""

import pytest

from app.core.phone_numbers import is_phone_number
from app.modules.restaurants.validation import CURRENCY_CODES, is_currency_code, is_time_zone


@pytest.mark.parametrize(
    "time_zone",
    ["America/Toronto", "America/New_York", "Europe/Paris", "Asia/Kolkata", "UTC"],
)
def test_iana_time_zones_are_valid(time_zone: str) -> None:
    assert is_time_zone(time_zone)


@pytest.mark.parametrize(
    "time_zone",
    [
        "",
        "Toronto",
        "America/Nowhere",
        "america/toronto",  # zone names are case-sensitive
        " America/Toronto",  # callers trim first
        "EST-5",
        "../../etc/passwd",
        "/usr/share/zoneinfo/UTC",
    ],
)
def test_other_time_zones_are_not(time_zone: str) -> None:
    assert not is_time_zone(time_zone)


@pytest.mark.parametrize("currency", ["CAD", "USD", "EUR", "MXN", "JPY", "XCD"])
def test_iso_4217_codes_are_valid(currency: str) -> None:
    assert is_currency_code(currency)


@pytest.mark.parametrize(
    "currency",
    [
        "",
        "cad",  # callers put the code in capitals first
        "CA",
        "CADD",
        "ABC",  # three letters, but not a currency
        "XXX",  # "no currency"
        "XTS",  # reserved for testing
        "XAU",  # gold, not money a restaurant charges in
        "USN",  # a fund code, not a currency
        "HRK",  # withdrawn when Croatia adopted the euro
    ],
)
def test_other_currencies_are_not(currency: str) -> None:
    assert not is_currency_code(currency)


def test_every_currency_code_is_three_capital_letters() -> None:
    # The database's ck_restaurants_currency allows only this shape.
    assert all(len(code) == 3 and code.isalpha() and code.isupper() for code in CURRENCY_CODES)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("+1 (514) 555-0100", True),
        ("5145550100", True),
        ("514.555.0100", True),
        ("555-0100", True),  # 7 digits, the shortest allowed
        ("555-010", False),
        ("+1234567890123456", False),  # 16 digits, longer than E.164 allows
        ("514 555 0100 ext 2", False),
        ("call me", False),
    ],
)
def test_is_phone_number(value: str, expected: bool) -> None:
    assert is_phone_number(value) is expected
