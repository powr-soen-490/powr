# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""The restaurant's address through the API and in the database (issue #186)."""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import IntegrityError

from app.core.database import migrate_up
from tests.integration.helpers import add_restaurant

ClientFactory = Callable[[], TestClient]
SignUp = Callable[[TestClient, str], dict[str, Any]]

BOCA = {
    "address_line1": "123 Main Street",
    "city": "Boca Raton",
    "region": "fl",
    "postal_code": "33431-1234",
    "country": "us",
}


def test_owner_saves_and_reads_the_address(
    make_client: ClientFactory, sign_up_owner: SignUp
) -> None:
    owner = make_client()
    sign_up_owner(owner, "owner@mykonos.example")
    assert owner.get("/api/restaurant").json()["address"] is None

    saved = owner.put("/api/restaurant/address", json=BOCA)
    assert saved.status_code == 200, saved.text
    expected = {
        "address_line1": "123 Main Street",
        "address_line2": None,
        "city": "Boca Raton",
        "region": "FL",
        "postal_code": "33431",
        "country": "US",
    }
    assert saved.json()["address"] == expected
    assert owner.get("/api/restaurant").json()["address"] == expected


def test_every_member_reads_whether_the_pos_is_connected(
    make_client: ClientFactory, sign_up_owner: SignUp, migrated_engine: Engine
) -> None:
    owner = make_client()
    restaurant_id = sign_up_owner(owner, "owner@mykonos.example")["restaurant_id"]
    assert owner.get("/api/restaurant").json()["pos_connected"] is False

    with migrated_engine.begin() as db:
        db.execute(
            text(
                "INSERT INTO pos_connections (restaurant_id, provider, location_id) "
                "VALUES (:restaurant_id, 'TOAST', 'loc-1')"
            ),
            {"restaurant_id": restaurant_id},
        )
    assert owner.get("/api/restaurant").json()["pos_connected"] is True


def test_address_can_be_replaced(make_client: ClientFactory, sign_up_owner: SignUp) -> None:
    owner = make_client()
    sign_up_owner(owner, "owner@mykonos.example")
    owner.put("/api/restaurant/address", json={**BOCA, "address_line2": "Suite 4"})
    moved = {
        "address_line1": "1 Rue Sainte-Catherine",
        "city": "Montreal",
        "region": "QC",
        "postal_code": "h2x1y4",
        "country": "CA",
    }
    address = owner.put("/api/restaurant/address", json=moved).json()["address"]
    assert (address["postal_code"], address["address_line2"]) == ("H2X 1Y4", None)


def test_each_restaurant_sees_only_its_own_address(
    make_client: ClientFactory, sign_up_owner: SignUp
) -> None:
    mykonos, other = make_client(), make_client()
    sign_up_owner(mykonos, "owner@mykonos.example")
    sign_up_owner(other, "owner@other.example")
    mykonos.put("/api/restaurant/address", json=BOCA)

    assert other.get("/api/restaurant").json()["address"] is None
    assert mykonos.get("/api/restaurant").json()["address"]["city"] == "Boca Raton"


def test_bad_address_is_refused_and_nothing_changes(
    make_client: ClientFactory, sign_up_owner: SignUp
) -> None:
    owner = make_client()
    sign_up_owner(owner, "owner@mykonos.example")
    owner.put("/api/restaurant/address", json=BOCA)

    refused = owner.put("/api/restaurant/address", json={**BOCA, "region": "QC"})
    assert refused.status_code == 422
    assert refused.json()["detail"] == "region: Choose a state from the list."
    assert owner.get("/api/restaurant").json()["address"]["region"] == "FL"


def test_address_needs_a_session(make_client: ClientFactory) -> None:
    assert make_client().get("/api/restaurant").status_code == 401
    assert make_client().put("/api/restaurant/address", json=BOCA).status_code == 401


def test_database_refuses_half_an_address(migrated: Connection) -> None:
    restaurant_id = add_restaurant(migrated)
    with pytest.raises(IntegrityError, match="ck_restaurants_address"):
        migrated.execute(
            text("UPDATE restaurants SET city = 'Boca Raton' WHERE id = :id"),
            {"id": restaurant_id},
        )


def test_database_refuses_other_countries(migrated: Connection) -> None:
    restaurant_id = add_restaurant(migrated)
    with pytest.raises(IntegrityError, match="ck_restaurants_country"):
        migrated.execute(
            text("""
                UPDATE restaurants
                SET address_line1 = '1 Calle', city = 'Ciudad', region = 'CM',
                    postal_code = '06000', country = 'MX'
                WHERE id = :id
            """),
            {"id": restaurant_id},
        )


def test_address_script_is_safe_to_run_again(migrated_engine: Engine) -> None:
    migrate_up(migrated_engine)
    with migrated_engine.connect() as connection:
        constraints = connection.execute(
            text("SELECT count(*) FROM pg_constraint WHERE conname LIKE 'ck_restaurants_%'")
        ).scalar_one()
    assert constraints == 2
