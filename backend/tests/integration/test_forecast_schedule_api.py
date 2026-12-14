# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Schedule API enforces frequency limits and restaurant isolation."""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

ClientFactory = Callable[[], TestClient]
SignUp = Callable[[TestClient, str], dict[str, Any]]


def test_schedules_are_persisted_per_restaurant(
    make_client: ClientFactory, sign_up_owner: SignUp
) -> None:
    first, second = make_client(), make_client()
    sign_up_owner(first, "one@example.com")
    sign_up_owner(second, "two@example.com")
    assert first.get("/api/forecast/schedule").json() == {"frequency": "weekly", "start_day": 0}
    assert (
        first.put("/api/forecast/schedule", json={"frequency": "daily", "start_day": 2}).status_code
        == 200
    )
    assert first.get("/api/forecast/schedule").json() == {"frequency": "daily", "start_day": 2}
    assert second.get("/api/forecast/schedule").json() == {"frequency": "weekly", "start_day": 0}


@pytest.mark.parametrize(
    "schedule",
    [
        {"frequency": "hourly", "start_day": 0},
        {"frequency": "daily", "start_day": 7},
        {"frequency": "daily", "start_day": True},
        {"frequency": "daily", "start_day": 0, "runs_per_day": 2},
    ],
)
def test_invalid_schedules_are_rejected(
    make_client: ClientFactory, sign_up_owner: SignUp, schedule: dict[str, object]
) -> None:
    client = make_client()
    sign_up_owner(client, "owner@example.com")
    assert client.put("/api/forecast/schedule", json=schedule).status_code == 422
    assert client.get("/api/forecast/schedule").json() == {"frequency": "weekly", "start_day": 0}


def test_schedule_requires_authentication(make_client: ClientFactory) -> None:
    client = make_client()
    assert client.get("/api/forecast/schedule").status_code == 401
    assert (
        client.put(
            "/api/forecast/schedule", json={"frequency": "weekly", "start_day": 0}
        ).status_code
        == 401
    )
