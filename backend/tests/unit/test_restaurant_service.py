# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Restaurant creation, updates, archiving and member rules (issue #205), without a database:
the repository is replaced by fakes."""

import logging
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.pos import connection_service
from app.modules.restaurants import repository, service

PHONE = "+1 (514) 555-0100"
RESTAURANT_ID = uuid4()
OWNER_ID = uuid4()
OTHER_ID = uuid4()


class FakeSession(Session):
    """Counts commits and rollbacks; never connects."""

    def __init__(self) -> None:
        super().__init__()
        self.commits = 0
        self.rollbacks = 0

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1


def row(**changes: Any) -> dict[str, Any]:
    values: dict[str, Any] = {
        "id": RESTAURANT_ID,
        "name": "Mykonos Grill",
        "address_line1": None,
        "address_line2": None,
        "city": None,
        "region": None,
        "postal_code": None,
        "country": None,
        "phone_number": None,
        "time_zone": "America/Toronto",
        "currency": "CAD",
        "onboarding_completed_at": None,
    }
    return {**values, **changes}


def member_row(user_id: UUID, role: str) -> dict[str, Any]:
    return {
        "user_id": user_id,
        "email": "john@example.com",
        "first_name": "John",
        "last_name": "Doe",
        "role": role,
    }


@pytest.fixture
def db() -> FakeSession:
    return FakeSession()


@pytest.fixture(autouse=True)
def no_pos_connection(monkeypatch: pytest.MonkeyPatch) -> None:
    # Reading a restaurant also says whether its POS is connected; no test here has one.
    monkeypatch.setattr(connection_service, "get_toast_connection", lambda *_a: None)


def test_create_saves_the_restaurant_and_its_owner_together(
    db: FakeSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    saved: list[Any] = []

    def insert(_db: object, values: dict[str, Any]) -> dict[str, Any]:
        saved.append(values)
        return row(**values)

    monkeypatch.setattr(repository, "insert_restaurant", insert)
    monkeypatch.setattr(
        repository, "insert_owner", lambda _db, rid, uid: saved.append(("owner", rid, uid))
    )

    restaurant = service.create_restaurant(
        db,
        user_id=OWNER_ID,
        name="  Mykonos Grill ",
        time_zone="America/Toronto",
        currency="cad",
        phone_number=f" {PHONE} ",
    )

    assert saved == [
        {
            "name": "Mykonos Grill",
            "phone_number": PHONE,
            "time_zone": "America/Toronto",
            "currency": "CAD",
        },
        ("owner", RESTAURANT_ID, OWNER_ID),
    ]
    assert (restaurant.currency, restaurant.phone_number) == ("CAD", PHONE)
    assert (db.commits, db.rollbacks) == (1, 0)


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"name": "   "}, "name"),
        ({"time_zone": "Mars/Olympus"}, "time_zone"),
        ({"currency": "ABC"}, "currency"),
        ({"phone_number": "call me"}, "phone_number"),
    ],
)
def test_create_checks_every_field_before_writing(
    db: FakeSession, monkeypatch: pytest.MonkeyPatch, changes: dict[str, str], field: str
) -> None:
    monkeypatch.setattr(repository, "insert_restaurant", lambda *_a: pytest.fail("must not save"))
    details = {"name": "Mykonos Grill", "time_zone": "UTC", "currency": "USD", **changes}

    with pytest.raises(service.InvalidRestaurantError) as error:
        service.create_restaurant(db, user_id=OWNER_ID, **details)

    assert error.value.field == field
    assert db.commits == 0


def test_a_failed_owner_insert_rolls_back_the_restaurant(
    db: FakeSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_args: object) -> None:
        raise IntegrityError("INSERT", {}, Exception("fk"))

    monkeypatch.setattr(repository, "insert_restaurant", lambda _db, values: row(**values))
    monkeypatch.setattr(repository, "insert_owner", fail)

    with pytest.raises(service.RestaurantStorageError):
        service.create_restaurant(
            db,
            user_id=OWNER_ID,
            name="Mykonos Grill",
            time_zone="UTC",
            currency="USD",
        )

    assert (db.commits, db.rollbacks) == (0, 1)


def test_database_errors_are_logged_without_the_phone_number(
    db: FakeSession, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    # PostgreSQL quotes the failing row in its DETAIL, phone number included.
    original = psycopg.errors.CheckViolation(f"Failing row contains (Mykonos Grill, {PHONE}).")

    def fail(*_args: object) -> None:
        raise IntegrityError("UPDATE restaurants", {}, original)

    monkeypatch.setattr(repository, "update_details", fail)
    caplog.set_level(logging.DEBUG)

    with pytest.raises(service.RestaurantStorageError) as error:
        service.update_restaurant(db, RESTAURANT_ID, {"phone_number": PHONE})

    assert "sqlstate=" in caplog.text
    assert PHONE not in caplog.text
    assert PHONE not in str(error.value)


def test_update_saves_only_the_given_details(
    db: FakeSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    saved: list[dict[str, Any]] = []

    def update(_db: object, _rid: UUID, values: dict[str, Any]) -> dict[str, Any]:
        saved.append(values)
        return row(**values)

    monkeypatch.setattr(repository, "update_details", update)

    restaurant = service.update_restaurant(
        db,
        RESTAURANT_ID,
        {"currency": "usd", "phone_number": "   "},
    )

    assert saved == [{"currency": "USD", "phone_number": None}]  # blank removes the number
    assert restaurant.currency == "USD"
    assert db.commits == 1


def test_update_without_changes_reads_the_restaurant(
    db: FakeSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(repository, "update_details", lambda *_a: pytest.fail("must not save"))
    monkeypatch.setattr(repository, "get_restaurant", lambda *_a: row())

    assert service.update_restaurant(db, RESTAURANT_ID, {}).name == "Mykonos Grill"


@pytest.mark.parametrize("field", ["name", "time_zone", "currency"])
def test_required_details_cannot_be_removed(db: FakeSession, field: str) -> None:
    with pytest.raises(service.InvalidRestaurantError) as error:
        service.update_restaurant(db, RESTAURANT_ID, {field: None})
    assert error.value.field == field


def test_update_of_an_archived_restaurant_is_not_found(
    db: FakeSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(repository, "update_details", lambda *_a: None)

    with pytest.raises(service.RestaurantNotFoundError):
        service.update_restaurant(db, RESTAURANT_ID, {"name": "Athens"})
    assert db.rollbacks == 1


def test_archive_twice_is_not_found(db: FakeSession, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(repository, "archive_restaurant", lambda *_a: False)

    with pytest.raises(service.RestaurantNotFoundError):
        service.archive_restaurant(db, RESTAURANT_ID)


class FakeMembers:
    """The restaurant's members by user id, behind the repository functions the service uses."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, roles: dict[UUID, str]) -> None:
        self.roles = roles
        self.locked = False
        monkeypatch.setattr(repository, "lock_restaurant", self.lock)
        monkeypatch.setattr(repository, "get_member_role", lambda _db, _rid, uid: roles.get(uid))
        monkeypatch.setattr(
            repository,
            "count_owners",
            lambda *_a: sum(role == "owner" for role in roles.values()),
        )
        monkeypatch.setattr(repository, "set_member_role", self.set_role)
        monkeypatch.setattr(repository, "delete_member", self.delete)

    def lock(self, _db: object, _rid: UUID) -> bool:
        self.locked = True
        return True

    def set_role(self, _db: object, _rid: UUID, uid: UUID, role: str) -> dict[str, Any]:
        self.roles[uid] = role
        return member_row(uid, role)

    def delete(self, _db: object, _rid: UUID, uid: UUID) -> bool:
        return self.roles.pop(uid, None) is not None


def test_the_last_owner_cannot_be_demoted(db: FakeSession, monkeypatch: pytest.MonkeyPatch) -> None:
    members = FakeMembers(monkeypatch, {OWNER_ID: "owner", OTHER_ID: "kitchen_manager"})

    with pytest.raises(service.LastOwnerError):
        service.change_member_role(db, RESTAURANT_ID, OWNER_ID, "kitchen_manager")

    assert members.locked
    assert members.roles[OWNER_ID] == "owner"
    assert db.rollbacks == 1


def test_the_last_owner_cannot_be_removed(db: FakeSession, monkeypatch: pytest.MonkeyPatch) -> None:
    members = FakeMembers(monkeypatch, {OWNER_ID: "owner"})

    with pytest.raises(service.LastOwnerError):
        service.remove_member(db, RESTAURANT_ID, OWNER_ID)

    assert OWNER_ID in members.roles


def test_an_owner_can_step_down_once_another_owner_exists(
    db: FakeSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    members = FakeMembers(monkeypatch, {OWNER_ID: "owner", OTHER_ID: "kitchen_manager"})

    promoted = service.change_member_role(db, RESTAURANT_ID, OTHER_ID, "owner")
    service.remove_member(db, RESTAURANT_ID, OWNER_ID)

    assert promoted.role == "owner"
    assert members.roles == {OTHER_ID: "owner"}
    assert db.commits == 2


def test_the_last_owner_can_keep_the_owner_role(
    db: FakeSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    FakeMembers(monkeypatch, {OWNER_ID: "owner"})

    assert service.change_member_role(db, RESTAURANT_ID, OWNER_ID, "owner").role == "owner"


def test_a_missing_member_is_not_found(db: FakeSession, monkeypatch: pytest.MonkeyPatch) -> None:
    FakeMembers(monkeypatch, {OWNER_ID: "owner"})

    with pytest.raises(service.MemberNotFoundError):
        service.remove_member(db, RESTAURANT_ID, OTHER_ID)
    with pytest.raises(service.MemberNotFoundError):
        service.change_member_role(db, RESTAURANT_ID, OTHER_ID, "owner")


def test_an_unknown_role_is_refused(db: FakeSession) -> None:
    with pytest.raises(service.InvalidRestaurantError) as error:
        service.change_member_role(db, RESTAURANT_ID, OTHER_ID, "admin")
    assert error.value.field == "role"
