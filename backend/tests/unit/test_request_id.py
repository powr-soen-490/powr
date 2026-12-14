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

    @app.get("/test/crash")
    def crash() -> None:
        raise RuntimeError("unhandled")

    return TestClient(app)


@pytest.fixture
def server_error_client(id_client: TestClient) -> TestClient:
    """Answers unhandled errors with a 500, as the server does, instead of raising in the test."""
    return TestClient(id_client.app, raise_server_exceptions=False)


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


def test_an_unhandled_error_500_carries_the_id(server_error_client: TestClient) -> None:
    response = server_error_client.get("/test/crash")

    assert response.status_code == 500
    assert response.text == "Internal Server Error"
    assert len(response.headers[REQUEST_ID_HEADER]) == 32


def test_an_unhandled_error_500_keeps_a_safe_incoming_id(server_error_client: TestClient) -> None:
    response = server_error_client.get("/test/crash", headers={REQUEST_ID_HEADER: "req-500"})

    assert response.status_code == 500
    assert response.headers[REQUEST_ID_HEADER] == "req-500"


def test_an_unhandled_error_is_still_raised_to_the_server(id_client: TestClient) -> None:
    # The error keeps propagating after the 500 is sent, so the server still logs it.
    with pytest.raises(RuntimeError, match="unhandled"):
        id_client.get("/test/crash")


def test_the_id_is_cleared_after_the_request(id_client: TestClient) -> None:
    id_client.get("/test/request-id")
    assert get_request_id() == "-"
