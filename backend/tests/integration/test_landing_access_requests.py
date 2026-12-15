# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Integration tests for issue #234: an owner asks for access from the landing page, through the
real API and a real database, and the powr team sees the request on its Access requests page.
Bots that fill in the honeypot and clients over the rate limit save nothing; a saved request
gets a "request received" email."""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from app.integrations.email.fake import FakeEmailSender
from tests.conftest import signup_payload

ClientFactory = Callable[[], TestClient]

URL = "/api/access-requests"
ADMIN_URL = "/api/admin/access-requests"


def payload(email: str, **changes: Any) -> dict[str, Any]:
    values: dict[str, Any] = {
        "name": "John Pappas",
        "email": email,
        "restaurant_name": "Mykonos Grill",
        "city": "Montreal",
        "pos": "toast",
        "website": "mykonosgrill.example.com",
        "note": "We open a second location in March.",
        "company_fax": "",
    }
    values.update(changes)
    return values


def owner_requests(engine: Engine, email: str) -> list[dict[str, Any]]:
    with engine.connect() as connection:
        rows = connection.execute(
            text("SELECT * FROM access_requests WHERE LOWER(email) = :email"),
            {"email": email.lower()},
        ).all()
    return [dict(row._mapping) for row in rows]


def test_toast_and_other_requests_reach_the_admin_page(
    make_client: ClientFactory, platform_admin: TestClient
) -> None:
    visitor = make_client()

    toast = visitor.post(URL, json=payload("John@Mykonos.example.com"))
    other = visitor.post(URL, json=payload("elena@athens.example.com", pos="other", note=None))

    assert (toast.status_code, other.status_code) == (202, 202)
    listed = platform_admin.get(ADMIN_URL)
    assert listed.status_code == 200, listed.text
    by_email = {request["email"]: request for request in listed.json()}
    john = by_email["john@mykonos.example.com"]
    assert john["role"] == "owner"
    assert john["status"] == "pending"
    assert john["restaurant_id"] is None
    assert john["restaurant_name"] == "Mykonos Grill"
    assert john["requester_name"] == "John Pappas"
    assert john["city"] == "Montreal"
    assert john["pos"] == "toast"
    assert john["website"] == "mykonosgrill.example.com"
    assert john["requested_by_email"] is None
    elena = by_email["elena@athens.example.com"]
    assert (elena["status"], elena["pos"], elena["note"]) == ("waitlist", "other", None)


def test_asking_again_keeps_one_request_and_sends_one_email(
    make_client: ClientFactory, migrated_engine: Engine, email_outbox: FakeEmailSender
) -> None:
    visitor = make_client()
    email = "john@mykonos.example.com"

    first = visitor.post(URL, json=payload(email))
    again = visitor.post(URL, json=payload(email.upper(), city="Laval"))

    assert (first.status_code, again.status_code) == (202, 202)
    rows = owner_requests(migrated_engine, email)
    assert len(rows) == 1
    assert rows[0]["city"] == "Montreal"
    assert [message.to for message in email_outbox.sent] == [email]


def test_an_existing_account_gets_the_same_answer_and_no_request(
    make_client: ClientFactory, migrated_engine: Engine, email_outbox: FakeEmailSender
) -> None:
    email = "john@mykonos.example.com"
    member = make_client()
    assert member.post("/api/auth/signup", json=signup_payload(email)).status_code == 201

    response = make_client().post(URL, json=payload(email))

    assert response.status_code == 202
    assert owner_requests(migrated_engine, email) == []
    assert email_outbox.sent == []


def test_a_waitlisted_request_can_be_approved(
    make_client: ClientFactory, platform_admin: TestClient, migrated_engine: Engine
) -> None:
    email = "elena@athens.example.com"
    assert make_client().post(URL, json=payload(email, pos="other")).status_code == 202
    request_id = owner_requests(migrated_engine, email)[0]["id"]

    approved = platform_admin.post(f"{ADMIN_URL}/{request_id}/approve")

    assert approved.status_code == 200, approved.text
    assert approved.json()["request"]["status"] == "approved"


@pytest.mark.parametrize(("pos", "next_step"), [("toast", "reply by email"), ("other", "waitlist")])
def test_a_saved_request_gets_a_request_received_email(
    make_client: ClientFactory, email_outbox: FakeEmailSender, pos: str, next_step: str
) -> None:
    email = "john@mykonos.example.com"

    assert make_client().post(URL, json=payload(email, pos=pos)).status_code == 202

    [message] = email_outbox.sent
    assert message.to == email
    assert message.subject == "We received your powr access request"
    assert next_step in message.text
    # Nothing the visitor typed: the address was never checked, so it could be anyone's.
    for typed in ("John Pappas", "Mykonos Grill", "Montreal", "second location"):
        assert typed not in message.text
        assert typed not in message.html


def test_a_filled_honeypot_gets_the_same_answer_and_saves_nothing(
    make_client: ClientFactory, migrated_engine: Engine, email_outbox: FakeEmailSender
) -> None:
    email = "bot@spam.example.com"

    response = make_client().post(URL, json=payload(email, company_fax="+1 555 0100"))

    assert response.status_code == 202
    assert response.content == b""
    assert owner_requests(migrated_engine, email) == []
    assert email_outbox.sent == []


def test_one_client_is_limited_to_ten_requests_an_hour(
    make_client: ClientFactory, migrated_engine: Engine
) -> None:
    visitor = make_client()
    for number in range(10):
        sent = visitor.post(URL, json=payload(f"owner{number}@example.com"))
        assert sent.status_code == 202, number

    refused = visitor.post(URL, json=payload("owner10@example.com"))

    assert refused.status_code == 429
    assert owner_requests(migrated_engine, "owner10@example.com") == []
    # A forwarded header from an untrusted client does not reset the count.
    spoofed = visitor.post(
        URL, json=payload("owner11@example.com"), headers={"X-Forwarded-For": "192.0.2.1"}
    )
    assert spoofed.status_code == 429
