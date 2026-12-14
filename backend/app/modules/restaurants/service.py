# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Rules for the restaurant's details: address, phone number, time zone and currency. No HTTP
handling here.

Postal codes are stored in one standard form per country, so the vendor marketplace can match
them by prefix: US ZIP codes keep their first 5 digits (33431-1234 -> 33431) and Canadian
postal codes are upper case with one space (h3a0g4 -> H3A 0G4).

Phone numbers are personal data: no log line or error message here includes them.
"""

import logging
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.logging_config import describe_database_error
from app.core.phone_numbers import is_phone_number
from app.modules.pos import connection_service, credential_service
from app.modules.restaurants import repository
from app.modules.restaurants.regions import COUNTRIES
from app.modules.restaurants.validation import is_currency_code, is_time_zone

logger = logging.getLogger(__name__)

# Same values as app.core.auth; not imported, so this module stays free of FastAPI.
OWNER = "owner"
KITCHEN_MANAGER = "kitchen_manager"
ROLES = frozenset({OWNER, KITCHEN_MANAGER})

US_ZIP = re.compile(r"(\d{5})(-?\d{4})?")
# Canada Post never uses D, F, I, O, Q or U, and never W or Z as the first letter.
CA_POSTAL = re.compile(r"[ABCEGHJ-NPRSTVXY]\d[ABCEGHJ-NPRSTV-Z]\d[ABCEGHJ-NPRSTV-Z]\d")


class RestaurantError(Exception):
    """Base class for restaurant errors the API turns into HTTP responses."""


class RestaurantNotFoundError(RestaurantError):
    """The signed-in user's restaurant no longer exists or was archived."""


class MemberNotFoundError(RestaurantError):
    """The user is not a member of this restaurant."""


class LastOwnerError(RestaurantError):
    """The change would leave the restaurant without an owner."""


class InvalidRestaurantError(RestaurantError):
    """One field breaks a rule. The message is written for the user and never repeats the
    submitted value."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(f"{field}: {message}")
        self.field = field


class InvalidAddressError(InvalidRestaurantError):
    """One field of the address breaks a rule."""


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
    # Personal data: kept out of repr so logging a restaurant never prints it.
    phone_number: str | None = field(default=None, repr=False)
    # None for restaurants created before these were asked for
    time_zone: str | None = None
    currency: str | None = None
    onboarding_completed_at: datetime | None = None
    # Whether the restaurant's POS (Toast for now) is connected. Every member can read it, so
    # the dashboard knows whether its numbers come from real sales (the POS settings are
    # owner only).
    pos_connected: bool = False


@dataclass(frozen=True)
class Member:
    user_id: UUID
    email: str
    first_name: str | None
    last_name: str | None
    role: str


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


def check_time_zone(value: str) -> str:
    """The IANA time zone name (e.g. America/Toronto), or InvalidRestaurantError."""
    time_zone = value.strip()
    if not is_time_zone(time_zone):
        raise InvalidRestaurantError("time_zone", "Choose a time zone like America/Toronto.")
    return time_zone


def check_currency(value: str) -> str:
    """The ISO 4217 code in capitals (cad -> CAD), or InvalidRestaurantError."""
    currency = value.strip().upper()
    if not is_currency_code(currency):
        raise InvalidRestaurantError("currency", "Choose a currency code like CAD or USD.")
    return currency


def check_phone_number(value: str | None) -> str | None:
    """The trimmed phone number, None when left blank, or InvalidRestaurantError."""
    phone_number = (value or "").strip()
    if not phone_number:
        return None
    if not is_phone_number(phone_number):
        raise InvalidRestaurantError("phone_number", "Enter a valid phone number.")
    return phone_number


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
    return Restaurant(
        id=row["id"],
        name=row["name"],
        address=address,
        phone_number=row["phone_number"],
        time_zone=row["time_zone"],
        currency=row["currency"],
        onboarding_completed_at=row["onboarding_completed_at"],
    )


def _member(row: dict[str, Any]) -> Member:
    return Member(
        user_id=row["user_id"],
        email=row["email"],
        first_name=row["first_name"],
        last_name=row["last_name"],
        role=row["role"],
    )


def _storage_error(exc: SQLAlchemyError) -> RestaurantStorageError:
    # Only a summary naming the constraint is logged: the full error can quote the row, phone
    # number included.
    logger.error("Database error while handling a restaurant (%s)", describe_database_error(exc))
    return RestaurantStorageError()


def _read[T](action: Callable[[], T]) -> T:
    try:
        return action()
    except SQLAlchemyError as exc:
        raise _storage_error(exc) from exc


def _write[T](db: Session, action: Callable[[], T]) -> T:
    """Runs the action and commits, or rolls back everything it wrote."""
    try:
        result = action()
        db.commit()
    except RestaurantError:
        db.rollback()
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        raise _storage_error(exc) from exc
    return result


def _found(row: dict[str, Any] | None) -> Restaurant:
    if row is None:
        raise RestaurantNotFoundError
    return _restaurant(row)


def _with_pos(db: Session, restaurant: Restaurant) -> Restaurant:
    try:
        connected = connection_service.get_toast_connection(db, restaurant.id) is not None
    except credential_service.ConnectionStorageError as exc:
        raise RestaurantStorageError from exc
    return replace(restaurant, pos_connected=connected)


def get_restaurant(db: Session, restaurant_id: UUID) -> Restaurant:
    return _with_pos(db, _found(_read(lambda: repository.get_restaurant(db, restaurant_id))))


def create_restaurant(
    db: Session,
    *,
    user_id: UUID,
    name: str,
    time_zone: str,
    currency: str,
    phone_number: str | None = None,
) -> Restaurant:
    """Creates the restaurant with the user as its owner, in one transaction."""
    values = {
        "name": _required_name(name),
        "phone_number": check_phone_number(phone_number),
        "time_zone": check_time_zone(time_zone),
        "currency": check_currency(currency),
    }

    def create() -> dict[str, Any]:
        row = repository.insert_restaurant(db, values)
        repository.insert_owner(db, row["id"], user_id)
        return row

    return _restaurant(_write(db, create))


def list_owned_restaurants(db: Session, *, user_id: UUID) -> list[Restaurant]:
    """The user's active restaurants where they are an owner; archived ones are left out."""
    rows = _read(lambda: repository.list_owned_restaurants(db, user_id))
    return [_with_pos(db, _restaurant(row)) for row in rows]


def _required_name(value: str | None) -> str:
    name = (value or "").strip()
    if not name:
        raise InvalidRestaurantError("name", "Enter the restaurant's name.")
    return name


def _required(field_name: str, value: str | None) -> str:
    if value is None:
        raise InvalidRestaurantError(field_name, "This field cannot be empty.")
    return value


def _checked_details(changes: Mapping[str, str | None]) -> dict[str, str | None]:
    checks: dict[str, Callable[[str | None], str | None]] = {
        "name": _required_name,
        "phone_number": check_phone_number,
        "time_zone": lambda value: check_time_zone(_required("time_zone", value)),
        "currency": lambda value: check_currency(_required("currency", value)),
    }
    unknown = set(changes) - set(checks)
    if unknown:
        raise InvalidRestaurantError(sorted(unknown)[0], "This field cannot be changed here.")
    return {key: checks[key](value) for key, value in changes.items()}


def update_restaurant(
    db: Session, restaurant_id: UUID, changes: Mapping[str, str | None]
) -> Restaurant:
    """Saves the details in ``changes`` (name, phone_number, time_zone, currency); the others
    keep their value. A phone_number of None or blank removes it."""
    values = _checked_details(changes)
    if not values:
        return get_restaurant(db, restaurant_id)
    saved = _write(db, lambda: _found(repository.update_details(db, restaurant_id, values)))
    return _with_pos(db, saved)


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
    return _with_pos(
        db, _write(db, lambda: _found(repository.update_address(db, restaurant_id, values)))
    )


def archive_restaurant(db: Session, restaurant_id: UUID) -> None:
    """Archives the restaurant: its data stays, but it can no longer be picked or reached."""

    def archive() -> None:
        if not repository.archive_restaurant(db, restaurant_id):
            raise RestaurantNotFoundError

    _write(db, archive)


def list_members(db: Session, restaurant_id: UUID) -> list[Member]:
    return [_member(row) for row in _read(lambda: repository.list_members(db, restaurant_id))]


def _check_owner_stays(
    db: Session, restaurant_id: UUID, user_id: UUID, new_role: str | None
) -> None:
    """Locks the restaurant, then refuses the change if the member is missing or it would leave
    no owner. The lock makes two owners demoting each other at once run one after the other."""
    if not repository.lock_restaurant(db, restaurant_id):
        raise RestaurantNotFoundError
    role = repository.get_member_role(db, restaurant_id, user_id)
    if role is None:
        raise MemberNotFoundError
    if role == OWNER and new_role != OWNER and repository.count_owners(db, restaurant_id) <= 1:
        raise LastOwnerError


def change_member_role(db: Session, restaurant_id: UUID, user_id: UUID, role: str) -> Member:
    """Makes the member an owner or a kitchen manager; demoting the last owner is refused."""
    if role not in ROLES:
        raise InvalidRestaurantError("role", "Choose owner or kitchen_manager.")

    def change() -> dict[str, Any]:
        _check_owner_stays(db, restaurant_id, user_id, role)
        row = repository.set_member_role(db, restaurant_id, user_id, role)
        if row is None:
            raise MemberNotFoundError
        return row

    return _member(_write(db, change))


def remove_member(db: Session, restaurant_id: UUID, user_id: UUID) -> None:
    """Removes the member from the restaurant; removing the last owner is refused. Their account
    and their other memberships stay."""

    def remove() -> None:
        _check_owner_stays(db, restaurant_id, user_id, None)
        if not repository.delete_member(db, restaurant_id, user_id):
            raise MemberNotFoundError

    _write(db, remove)
