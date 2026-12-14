# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""The latest forecast API reads only completed runs of the current restaurant."""

from collections.abc import Callable
from typing import Any
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, text

ClientFactory = Callable[[], TestClient]
SignUp = Callable[[TestClient, str], dict[str, Any]]


def insert_run(connection: Connection, restaurant_id: str, state: str, created: str) -> UUID:
    run_id: UUID = connection.execute(
        text("""
            INSERT INTO forecast_runs (
                restaurant_id, provider, status, model_version, hyperparameters,
                training_start, training_end, created_at, finished_at
            ) VALUES (
                :restaurant_id, 'TOAST', :state, 'test', '{}', '2026-01-01', '2026-11-25',
                CAST(:created AS timestamptz), CAST(:created AS timestamptz)
            ) RETURNING id
        """),
        {"restaurant_id": restaurant_id, "state": state, "created": created},
    ).scalar_one()
    return run_id


def test_latest_completed_run_is_scoped_and_includes_holiday_and_confidence(
    make_client: ClientFactory, sign_up_owner: SignUp, migrated_engine: Engine
) -> None:
    first, second = make_client(), make_client()
    first_id = sign_up_owner(first, "one@example.com")["restaurant_id"]
    second_id = sign_up_owner(second, "two@example.com")["restaurant_id"]
    assert first.get("/api/forecast/latest").json() is None
    with migrated_engine.begin() as connection:
        old = insert_run(connection, first_id, "done", "2026-11-24T00:00:00Z")
        latest = insert_run(connection, first_id, "done", "2026-11-25T00:00:00Z")
        insert_run(connection, first_id, "failed", "2026-11-26T00:00:00Z")
        other = insert_run(connection, second_id, "done", "2026-11-27T00:00:00Z")
        for restaurant_id, run_id, name in (
            (first_id, old, "Old"),
            (first_id, latest, "Gyro"),
            (second_id, other, "Other"),
        ):
            connection.execute(
                text("""
                    INSERT INTO dish_forecasts (
                        restaurant_id, forecast_run_id, pos_item_id, item_name, business_date,
                        p10, p50, p90, low_confidence
                    ) VALUES (:restaurant_id, :run_id, :name, :name, '2026-11-26',
                              2, 3, 5, true)
                """),
                {"restaurant_id": restaurant_id, "run_id": run_id, "name": name},
            )
    response = first.get("/api/forecast/latest")
    assert response.status_code == 200
    body = response.json()
    assert body["run_id"] == str(latest)
    assert body["forecasts"] == [
        {
            "item_id": "Gyro",
            "item_name": "Gyro",
            "business_date": "2026-11-26",
            "p10": "2.0000",
            "p50": "3.0000",
            "p90": "5.0000",
            "low_confidence": True,
            "holiday": "thanksgiving",
        }
    ]
    assert second.get("/api/forecast/latest").json()["forecasts"][0]["item_name"] == "Other"
    assert make_client().get("/api/forecast/latest").status_code == 401
