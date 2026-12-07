# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Unit tests for the X-Request-ID middleware."""

import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.request_id import REQUEST_ID_HEADER, get_request_id

logger = logging.getLogger("tests.request_id")


@pytest.fixture
def id_client(app: FastAPI) -> TestClient:
    @app.get("/test/request-id")
    def echo_request_id() -> dict[str, str]:  # A sync endpoint, run in a worker thread.
        logger.warning("handling")
        return {"request_id": get_request_id()}

    return TestClient(app)


def test_a_new_request_id_is_returned_and_seen_by_the_endpoint(id_client: TestClient) -> None:
    response = id_client.get("/test/request-id")

    request_id = response.headers[REQUEST_ID_HEADER]
    assert len(request_id) == 32
    assert response.json() == {"request_id": request_id}


def test_each_request_gets_its_own_id(id_client: TestClient) -> None:
    first = id_client.get("/test/request-id").headers[REQUEST_ID_HEADER]
    second = id_client.get("/test/request-id").headers[REQUEST_ID_HEADER]
    assert first != second


def test_a_safe_incoming_id_is_kept(id_client: TestClient) -> None:
    response = id_client.get("/test/request-id", headers={REQUEST_ID_HEADER: "abc-123.x_y"})
    assert response.headers[REQUEST_ID_HEADER] == "abc-123.x_y"
    assert response.json() == {"request_id": "abc-123.x_y"}


@pytest.mark.parametrize("unsafe", ["a" * 65, "two words", "line\tbreak", ""])
def test_an_unsafe_incoming_id_is_replaced(id_client: TestClient, unsafe: str) -> None:
    response = id_client.get("/test/request-id", headers={REQUEST_ID_HEADER: unsafe})
    assert response.headers[REQUEST_ID_HEADER] != unsafe


def test_log_lines_written_during_the_request_carry_its_id(
    id_client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger=logger.name):
        response = id_client.get("/test/request-id")

    [record] = [r for r in caplog.records if r.name == logger.name]
    assert record.__dict__["request_id"] == response.headers[REQUEST_ID_HEADER]


def test_error_responses_carry_the_id_too(id_client: TestClient) -> None:
    response = id_client.get("/no-such-route")
    assert response.status_code == 404
    assert REQUEST_ID_HEADER in response.headers


def test_the_id_is_cleared_after_the_request(id_client: TestClient) -> None:
    id_client.get("/test/request-id")
    assert get_request_id() == "-"
