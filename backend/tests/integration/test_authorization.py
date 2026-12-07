# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Integration tests for issues #41 and #205: the current-user dependency and the owner guard.

Each test runs in a throwaway database on the DATABASE_URL server and signs up real accounts
through /api/auth/signup. Skipped when that user cannot create databases.

Memberships and roles are read from the database on every request, so the tests that change
them reuse the session cookie from before the change.
"""

from collections.abc import Callable, Iterator

import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from app.core.auth import FORBIDDEN_ERROR, NO_RESTAURANT_ERROR, CurrentUserDep, OwnerDep
from app.core.config import Settings, get_settings
from app.core.database import migrate_up
from app.core.security import create_session_token
from app.main import create_app
from tests.conftest import signup_payload
from tests.integration.helpers import add_membership, add_restaurant

ClientFactory = Callable[[], TestClient]

# Test-only routes that stand in for real restaurant endpoints.
probe = APIRouter(prefix="/probe")


@probe.get("/me")
def whoami(user: CurrentUserDep) -> dict[str, str]:
    return {"restaurant_id": str(user.restaurant_id), "role": user.role}


@probe.post("/owner-only")
def owner_only(user: OwnerDep, body: dict[str, str] | None = None) -> dict[str, str]:
    return {"restaurant_id": str(user.restaurant_id)}


@pytest.fixture
def engine(scratch_engine: Engine) -> Engine:
    migrate_up(scratch_engine)
    return scratch_engine


@pytest.fixture
def new_client(engine: Engine) -> Iterator[Callable[[], TestClient]]:
    url = engine.url.render_as_string(hide_password=False)
    app = create_app(Settings(_env_file=None, database_url=url))
    app.include_router(probe)
    clients: list[TestClient] = []

    def make() -> TestClient:
        client = TestClient(app)
        clients.append(client)
        return client

    yield make
    for client in clients:
        client.close()


def sign_up_without_restaurant(client: TestClient, email: str) -> str:
    """Signs up through the API (no restaurant) and returns the user id."""
    response = client.post("/api/auth/signup", json=signup_payload(email))
    assert response.status_code == 201, response.text
    user_id: str = response.json()["user_id"]
    return user_id


def join_restaurant(engine: Engine, user_id: str, role: str = "owner") -> str:
    """Adds the user to a new restaurant and returns its id."""
    with engine.begin() as connection:
        restaurant_id = add_restaurant(connection, f"Restaurant {role} {user_id[:8]}")
        add_membership(connection, restaurant_id, user_id, role)
    return str(restaurant_id)


def pick(client: TestClient, restaurant_id: str) -> int:
    response = client.put("/api/auth/current-restaurant", json={"restaurant_id": restaurant_id})
    return response.status_code


def set_role(engine: Engine, user_id: str, restaurant_id: str, role: str) -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE restaurant_memberships SET role = :role "
                "WHERE user_id = :user_id AND restaurant_id = :restaurant_id"
            ),
            {"role": role, "user_id": user_id, "restaurant_id": restaurant_id},
        )


def remove_membership(engine: Engine, user_id: str, restaurant_id: str) -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                "DELETE FROM restaurant_memberships "
                "WHERE user_id = :user_id AND restaurant_id = :restaurant_id"
            ),
            {"user_id": user_id, "restaurant_id": restaurant_id},
        )


@pytest.fixture
def sign_up(engine: Engine) -> Callable[[TestClient, str], str]:
    """Signs up an owner of one new restaurant, picked for the session; returns its id."""

    def sign_up_owner(client: TestClient, email: str) -> str:
        restaurant_id = join_restaurant(engine, sign_up_without_restaurant(client, email))
        assert pick(client, restaurant_id) == 200
        return restaurant_id

    return sign_up_owner


SignUp = Callable[[TestClient, str], str]


def test_requests_without_a_session_get_401(new_client: ClientFactory) -> None:
    response = new_client().get("/probe/me")
    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated."}


def test_tampered_session_cookie_gets_401(new_client: ClientFactory) -> None:
    client = new_client()
    client.cookies.set(get_settings().session_cookie_name, "not-a-real-token")
    assert client.get("/probe/me").status_code == 401


def test_signed_in_owner_gets_their_restaurant(new_client: ClientFactory, sign_up: SignUp) -> None:
    client = new_client()
    restaurant_id = sign_up(client, "john@example.com")

    assert client.get("/probe/me").json() == {"restaurant_id": restaurant_id, "role": "owner"}
    assert client.post("/probe/owner-only").status_code == 200
    assert client.get("/api/auth/me").json()["email"] == "john@example.com"


def test_restaurant_comes_from_the_session_not_the_request(
    new_client: ClientFactory, sign_up: SignUp
) -> None:
    john, maria = new_client(), new_client()
    johns_restaurant = sign_up(john, "john@example.com")
    marias_restaurant = sign_up(maria, "maria@example.com")

    response = john.post("/probe/owner-only", json={"restaurant_id": marias_restaurant})

    assert response.json() == {"restaurant_id": johns_restaurant}


def test_user_without_a_restaurant_gets_a_clear_403_on_restaurant_routes(
    new_client: ClientFactory,
) -> None:
    client = new_client()
    sign_up_without_restaurant(client, "john@example.com")

    for response in (client.get("/probe/me"), client.post("/probe/owner-only")):
        assert response.status_code == 403
        assert response.json() == {"detail": NO_RESTAURANT_ERROR}
    # Still signed in: the account itself is reachable.
    assert client.get("/api/auth/me").status_code == 200


def test_kitchen_manager_is_refused_owner_only_routes(
    new_client: ClientFactory, engine: Engine, sign_up: SignUp
) -> None:
    restaurant_id = sign_up(new_client(), "john@example.com")
    with engine.begin() as connection:
        manager_id = connection.execute(
            text(
                "INSERT INTO users (email, password_hash) "
                "VALUES ('kim@example.com', 'x') RETURNING id"
            )
        ).scalar_one()
        connection.execute(
            text(
                "INSERT INTO restaurant_memberships (user_id, restaurant_id, role) "
                "VALUES (:user_id, :restaurant_id, 'kitchen_manager')"
            ),
            {"user_id": manager_id, "restaurant_id": restaurant_id},
        )
    manager = new_client()
    # Even a token that claims "owner" is refused: the role comes from the database.
    token = create_session_token(str(manager_id), restaurant_id, role="owner")
    manager.cookies.set(get_settings().session_cookie_name, token)

    assert manager.get("/probe/me").json()["role"] == "kitchen_manager"
    response = manager.post("/probe/owner-only")
    assert response.status_code == 403
    assert response.json() == {"detail": FORBIDDEN_ERROR}


def test_removed_member_loses_access_on_the_next_request(
    new_client: ClientFactory, engine: Engine
) -> None:
    client = new_client()
    user_id = sign_up_without_restaurant(client, "john@example.com")
    restaurant_id = join_restaurant(engine, user_id)
    assert pick(client, restaurant_id) == 200
    assert client.get("/probe/me").status_code == 200

    remove_membership(engine, user_id, restaurant_id)

    # Same cookie as before the removal.
    response = client.get("/probe/me")
    assert response.status_code == 403
    assert response.json() == {"detail": NO_RESTAURANT_ERROR}
    assert client.post("/probe/owner-only").status_code == 403
    me = client.get("/api/auth/me").json()
    assert (me["restaurant_id"], me["role"], me["restaurants"]) == (None, None, [])
    # Nor can the session pick the restaurant again.
    assert pick(client, restaurant_id) == 404


def test_demoted_owner_loses_owner_access_on_the_next_request(
    new_client: ClientFactory, engine: Engine
) -> None:
    client = new_client()
    user_id = sign_up_without_restaurant(client, "john@example.com")
    restaurant_id = join_restaurant(engine, user_id)
    assert pick(client, restaurant_id) == 200
    assert client.post("/probe/owner-only").status_code == 200

    set_role(engine, user_id, restaurant_id, "kitchen_manager")

    response = client.post("/probe/owner-only")
    assert response.status_code == 403
    assert response.json() == {"detail": FORBIDDEN_ERROR}
    assert client.get("/probe/me").json() == {
        "restaurant_id": restaurant_id,
        "role": "kitchen_manager",
    }


def test_removal_from_one_restaurant_keeps_access_to_the_others(
    new_client: ClientFactory, engine: Engine
) -> None:
    client = new_client()
    user_id = sign_up_without_restaurant(client, "john@example.com")
    first = join_restaurant(engine, user_id)
    second = join_restaurant(engine, user_id, role="kitchen_manager")
    assert pick(client, first) == 200

    remove_membership(engine, user_id, first)

    assert client.get("/probe/me").status_code == 403
    assert pick(client, second) == 200
    assert client.get("/probe/me").json() == {"restaurant_id": second, "role": "kitchen_manager"}
