# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Rules for the restaurant's address. No HTTP handling here.

Postal codes are stored in one standard form per country, so the vendor marketplace can match
them by prefix: US ZIP codes keep their first 5 digits (33431-1234 -> 33431) and Canadian
postal codes are upper case with one space (h3a0g4 -> H3A 0G4).
"""

import re
from dataclasses import dataclass, replace
from typing import Any
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.modules.pos import service as pos_service
from app.modules.restaurants import repository
from app.modules.restaurants.regions import COUNTRIES

US_ZIP = re.compile(r"(\d{5})(-?\d{4})?")
# Canada Post never uses D, F, I, O, Q or U, and never W or Z as the first letter.
CA_POSTAL = re.compile(r"[ABCEGHJ-NPRSTVXY]\d[ABCEGHJ-NPRSTV-Z]\d[ABCEGHJ-NPRSTV-Z]\d")


class RestaurantError(Exception):
    """Base class for restaurant errors the API turns into HTTP responses."""


class RestaurantNotFoundError(RestaurantError):
    """The signed-in user's restaurant no longer exists."""


class InvalidAddressError(RestaurantError):
    """One field of the address breaks a rule. The message is written for the user."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(f"{field}: {message}")
        self.field = field


class RestaurantStorageError(RestaurantError):
    """The database failed while reading or saving the restaurant."""


@dataclass(frozen=True)
class Address:
    line1: str
    line2: str | None
    city: str
    region: str  # state or province code, e.g. FL
    postal_code: str
    country: str  # ISO code: US or CA


@dataclass(frozen=True)
class Restaurant:
    id: UUID
    name: str
    address: Address | None  # None until the restaurant enters it
    # Whether the restaurant's POS (Toast for now) is connected. Every member can read it, so
    # the dashboard knows whether its numbers come from real sales (the POS settings are
    # owner only).
    pos_connected: bool = False


def normalize_postal_code(country: str, raw: str) -> str:
    """The postal code in its standard form for the country, or InvalidAddressError."""
    if country == "US":
        match = US_ZIP.fullmatch(raw.replace(" ", ""))
        if match is None:
            raise InvalidAddressError("postal_code", "Enter a 5-digit ZIP code, like 33431.")
        return match.group(1)
    compact = re.sub(r"[\s-]", "", raw).upper()
    if CA_POSTAL.fullmatch(compact) is None:
        raise InvalidAddressError("postal_code", "Enter a postal code like H3A 0G4.")
    return f"{compact[:3]} {compact[3:]}"


def check_address(address: Address) -> Address:
    """The address with its codes in standard form, or InvalidAddressError naming the field."""
    country = COUNTRIES.get(address.country.upper())
    if country is None:
        raise InvalidAddressError("country", "Choose the United States or Canada.")
    country_code = address.country.upper()
    region = address.region.upper()
    if region not in country.regions:
        raise InvalidAddressError(
            "region", f"Choose a {country.region_label.lower()} from the list."
        )
    return Address(
        line1=address.line1,
        line2=address.line2 or None,
        city=address.city,
        region=region,
        postal_code=normalize_postal_code(country_code, address.postal_code),
        country=country_code,
    )


def _restaurant(row: dict[str, Any]) -> Restaurant:
    address = None
    if row["country"] is not None:
        address = Address(
            line1=row["address_line1"],
            line2=row["address_line2"],
            city=row["city"],
            region=row["region"],
            postal_code=row["postal_code"],
            country=row["country"],
        )
    return Restaurant(id=row["id"], name=row["name"], address=address)


def get_restaurant(db: Session, restaurant_id: UUID) -> Restaurant:
    try:
        row = repository.get_restaurant(db, restaurant_id)
    except SQLAlchemyError as exc:
        raise RestaurantStorageError from exc
    if row is None:
        raise RestaurantNotFoundError
    return _with_pos(db, _restaurant(row))


def _with_pos(db: Session, restaurant: Restaurant) -> Restaurant:
    try:
        connected = pos_service.get_toast_connection(db, restaurant.id) is not None
    except pos_service.ConnectionStorageError as exc:
        raise RestaurantStorageError from exc
    return replace(restaurant, pos_connected=connected)


def update_address(db: Session, restaurant_id: UUID, address: Address) -> Restaurant:
    """Checks and saves the whole address, replacing the one before."""
    clean = check_address(address)
    values = {
        "address_line1": clean.line1,
        "address_line2": clean.line2,
        "city": clean.city,
        "region": clean.region,
        "postal_code": clean.postal_code,
        "country": clean.country,
    }
    try:
        row = repository.update_address(db, restaurant_id, values)
        if row is None:
            raise RestaurantNotFoundError
        db.commit()
    except RestaurantError:
        db.rollback()
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        raise RestaurantStorageError from exc
    return _with_pos(db, _restaurant(row))
