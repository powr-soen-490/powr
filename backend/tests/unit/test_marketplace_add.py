# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Add to my vendors: request checks and error responses (issue #186), without a database."""

from collections.abc import Iterator
from typing import cast
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.auth import CurrentUser, get_current_user
from app.core.database import get_db
from app.modules.marketplace import add_service, service
from app.modules.marketplace.add_service import InvalidAddError, ProductChoice
from app.modules.vendors import service as vendors_service

OWNER = CurrentUser(uuid4(), "john@example.com", uuid4(), "Mykonos Grill", "owner")


def test_at_least_one_product_is_needed() -> None:
    with pytest.raises(InvalidAddError, match="at least one product"):
        add_service.add_to_my_vendors(None, OWNER.restaurant_id, uuid4(), [])  # type: ignore[arg-type]


def test_a_product_is_chosen_once() -> None:
    product = uuid4()
    choices = [ProductChoice(product, uuid4()), ProductChoice(product, uuid4())]
    with pytest.raises(InvalidAddError, match="only once"):
        add_service.add_to_my_vendors(None, OWNER.restaurant_id, uuid4(), choices)  # type: ignore[arg-type]


def test_each_product_gets_its_own_ingredient() -> None:
    feta = uuid4()
    choices = [ProductChoice(uuid4(), feta), ProductChoice(uuid4(), feta)]
    with pytest.raises(InvalidAddError, match="different ingredient"):
        add_service.add_to_my_vendors(None, OWNER.restaurant_id, uuid4(), choices)  # type: ignore[arg-type]


def test_several_products_may_each_ask_for_a_new_ingredient() -> None:
    # None means "a new ingredient named like the product", so two of them are not a repeat
    choices = [ProductChoice(uuid4(), None), ProductChoice(uuid4(), None)]
    add_service._check_choices(choices)


def test_a_new_ingredient_added_twice_at_once_asks_to_try_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeDb:
        rolled_back = False

        def rollback(self) -> None:
            self.rolled_back = True

    def clash(*_a: object) -> None:
        raise IntegrityError("INSERT", {}, Exception("uq_ingredients_name"))

    monkeypatch.setattr(add_service, "restaurant_area", lambda *_a: None)
    monkeypatch.setattr(add_service, "_build_copy", clash)
    db = FakeDb()
    session = cast(Session, db)
    with pytest.raises(add_service.AddConflictError, match="Try again"):
        add_service.add_to_my_vendors(
            session, OWNER.restaurant_id, uuid4(), [ProductChoice(uuid4(), None)]
        )
    assert db.rolled_back


@pytest.fixture
def client(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setattr("app.core.feature_flags.is_feature_enabled", lambda _flag, _settings: True)
    app.dependency_overrides[get_db] = lambda: None
    app.dependency_overrides[get_current_user] = lambda: OWNER
    with TestClient(app) as test_client:
        yield test_client


BODY = {"products": [{"marketplace_product_id": str(uuid4()), "ingredient_id": str(uuid4())}]}


@pytest.mark.parametrize(
    ("error", "status_code", "detail"),
    [
        (InvalidAddError("Choose a product."), 422, "Choose a product."),
        (
            add_service.MarketplaceVendorNotFoundError(),
            404,
            "This vendor is not in the marketplace for your area.",
        ),
        (
            service.AddressRequiredError(),
            409,
            "Add your restaurant's address in Settings to see vendors near you.",
        ),
        (vendors_service.VendorConflictError("Already there."), 409, "Already there."),
        (add_service.AddConflictError("Try again."), 409, "Try again."),
        (vendors_service.VendorStorageError(), 500, "Could not save your vendors. Try again."),
        (service.MarketplaceStorageError(), 500, "Could not load the marketplace. Try again."),
    ],
)
def test_errors_become_clear_responses(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    error: Exception,
    status_code: int,
    detail: str,
) -> None:
    def fail(*_args: object, **_kwargs: object) -> None:
        raise error

    monkeypatch.setattr(add_service, "add_to_my_vendors", fail)
    response = client.post(f"/api/marketplace/vendors/{uuid4()}/add", json=BODY)
    assert response.status_code == status_code
    assert response.json()["detail"] == detail


def test_unknown_fields_are_refused(client: TestClient) -> None:
    response = client.post(
        f"/api/marketplace/vendors/{uuid4()}/add", json={**BODY, "is_preferred": True}
    )
    assert response.status_code == 422
