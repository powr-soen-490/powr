# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""How the restaurant service cleans and refuses a time zone, currency or phone number
(issue #205). Which values are valid is in test_restaurant_validation.py."""

import pytest

from app.modules.restaurants import service
from app.modules.restaurants.service import InvalidRestaurantError

PHONE = "+1 (514) 555-0100"


def test_time_zone_is_trimmed() -> None:
    assert service.check_time_zone("  America/Toronto ") == "America/Toronto"


@pytest.mark.parametrize("time_zone", ["", "Toronto", "america/toronto"])
def test_a_bad_time_zone_names_the_field(time_zone: str) -> None:
    with pytest.raises(InvalidRestaurantError) as error:
        service.check_time_zone(time_zone)
    assert error.value.field == "time_zone"
    assert str(error.value) == "time_zone: Choose a time zone like America/Toronto."


@pytest.mark.parametrize(("raw", "expected"), [("CAD", "CAD"), ("usd", "USD"), (" eur ", "EUR")])
def test_currency_is_trimmed_and_put_in_capitals(raw: str, expected: str) -> None:
    assert service.check_currency(raw) == expected


@pytest.mark.parametrize("currency", ["", "CA", "ABC", "$"])
def test_a_bad_currency_names_the_field(currency: str) -> None:
    with pytest.raises(InvalidRestaurantError) as error:
        service.check_currency(currency)
    assert error.value.field == "currency"
    assert str(error.value) == "currency: Choose a currency code like CAD or USD."


@pytest.mark.parametrize("blank", [None, "", "   "])
def test_a_blank_phone_number_is_stored_as_none(blank: str | None) -> None:
    assert service.check_phone_number(blank) is None


def test_a_phone_number_is_trimmed() -> None:
    assert service.check_phone_number(f"  {PHONE} ") == PHONE


@pytest.mark.parametrize("phone", ["call me", "123", "+1 514 555 0100 0100 0100", "514#5550100"])
def test_a_bad_phone_number_is_refused_without_repeating_it(phone: str) -> None:
    with pytest.raises(InvalidRestaurantError) as error:
        service.check_phone_number(phone)
    assert error.value.field == "phone_number"
    assert phone.strip() not in str(error.value)


def test_invalid_address_errors_are_invalid_restaurant_errors() -> None:
    # The router turns every InvalidRestaurantError into a 422.
    assert issubclass(service.InvalidAddressError, InvalidRestaurantError)
