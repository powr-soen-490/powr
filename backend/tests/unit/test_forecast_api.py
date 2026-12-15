# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""HTTP serialization and input validation for forecast endpoints."""

from datetime import UTC, date, datetime
from decimal import Decimal
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.auth import CurrentUser, get_current_user
from app.core.database import get_db
from app.modules.forecasting import read_service, schedule_service


@pytest.fixture
def forecast_user(app: FastAPI) -> CurrentUser:
    user = CurrentUser(uuid4(), "user@example.com", uuid4(), "Grill", "owner")
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_db] = lambda: Mock()
    return user


def test_latest_serializes_quantiles_and_holiday(
    client: TestClient, forecast_user: CurrentUser, monkeypatch: pytest.MonkeyPatch
) -> None:
    run_id = uuid4()
    point = read_service.ForecastPoint(
        "gyro",
        "Gyro",
        date(2026, 11, 26),
        Decimal("2.0"),
        Decimal("3.0"),
        Decimal("5.0"),
        True,
        "thanksgiving",
    )
    run = read_service.LatestForecast(
        run_id, datetime(2026, 11, 25, tzinfo=UTC), date(2026, 11, 25), [point], True
    )
    get_run = Mock(return_value=run)
    monkeypatch.setattr(read_service, "latest_run", get_run)
    response = client.get("/api/forecast/latest")
    assert response.status_code == 200
    assert response.json()["run_id"] == str(run_id)
    assert response.json()["low_confidence"] is True
    assert response.json()["forecasts"][0] == {
        "item_id": "gyro",
        "item_name": "Gyro",
        "business_date": "2026-11-26",
        "p10": "2.0",
        "p50": "3.0",
        "p90": "5.0",
        "low_confidence": True,
        "holiday": "thanksgiving",
    }
    assert get_run.call_args.args[1] == forecast_user.restaurant_id


@pytest.mark.parametrize(
    "schedule",
    [
        {"frequency": "hourly", "start_day": 0},
        {"frequency": "daily", "start_day": 7},
        {"frequency": "daily", "start_day": True},
        {"frequency": "daily", "start_day": 0, "runs_per_day": 2},
    ],
)
def test_rejects_more_frequent_or_invalid_settings(
    client: TestClient,
    forecast_user: CurrentUser,
    monkeypatch: pytest.MonkeyPatch,
    schedule: dict[str, object],
) -> None:
    save = Mock()
    monkeypatch.setattr(schedule_service, "save_schedule", save)
    assert client.put("/api/forecast/schedule", json=schedule).status_code == 422
    save.assert_not_called()


def test_manager_can_read_but_not_change_schedule(
    app: FastAPI, client: TestClient, forecast_user: CurrentUser, monkeypatch: pytest.MonkeyPatch
) -> None:
    manager = CurrentUser(
        forecast_user.user_id,
        forecast_user.email,
        forecast_user.restaurant_id,
        forecast_user.restaurant_name,
        "kitchen_manager",
    )
    app.dependency_overrides[get_current_user] = lambda: manager
    monkeypatch.setattr(schedule_service, "get_schedule", Mock(return_value=("weekly", 0)))
    assert client.get("/api/forecast/schedule").status_code == 200
    assert (
        client.put(
            "/api/forecast/schedule", json={"frequency": "daily", "start_day": 0}
        ).status_code
        == 403
    )
