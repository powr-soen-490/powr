# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Access requests (issue #220, U-S #17): the powr team approves everyone who joins powr.
No HTTP handling here.

A request is for an owner (invited by an admin, or asking on the landing page) or for a kitchen
manager an owner invited. Nobody gets an invite link until a platform admin approves the
request. Approving, declining and resending send their emails after the database work is
committed; a failed email never undoes the decision (send_email reports it as False).
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.parse import quote
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.modules.access_requests import repository
from app.modules.email.service import send_email
from app.modules.invites import service as invites_service

logger = logging.getLogger(__name__)

OWNER = "owner"
KITCHEN_MANAGER = "kitchen_manager"
STATUSES = frozenset({"pending", "approved", "declined", "waitlist"})
TOAST = "toast"
ACCEPT_PATH = "/accept-invite?token="


class AccessRequestError(Exception):
    """Base class for errors the API turns into HTTP responses."""


class AccessRequestNotFoundError(AccessRequestError):
    """No access request with this id."""


class AlreadyDecidedError(AccessRequestError):
    """The request was approved or declined already."""


class NotApprovedError(AccessRequestError):
    """Only an approved request has a link to resend."""


class InviteAlreadyUsedError(AccessRequestError):
    """The person already used their link, so there is nothing to resend."""


class AccountAlreadyExistsError(AccessRequestError):
    """This email already has a powr account: it logs in and adds its restaurant instead."""


class AlreadyMemberError(AccessRequestError):
    """This email already belongs to the restaurant."""


class TooManyRequestsError(AccessRequestError):
    """This client sent too many landing-page requests in the current window."""


class AccessRequestStorageError(AccessRequestError):
    """The database failed while handling the request."""


@dataclass(frozen=True)
class AccessRequest:
    id: UUID
    role: str
    email: str
    status: str
    restaurant_id: UUID | None
    restaurant_name: str | None
    requested_by_email: str | None
    decided_by_email: str | None
    decided_at: datetime | None
    created_at: datetime
    invite_expires_at: datetime | None
    invite_accepted_at: datetime | None
    # What an owner told us on the landing page; None for everyone else
    requester_name: str | None = None
    city: str | None = None
    pos: str | None = None
    website: str | None = None
    note: str | None = None


@dataclass(frozen=True)
class Decision:
    """A request after an admin acted on it, and whether its email went out."""

    request: AccessRequest
    email_sent: bool


def _app_url() -> str:
    """The frontend's origin for invite links: FRONTEND_BASE_URL, or else the first CORS origin
    (the frontend itself; http://localhost:5173 locally)."""
    settings = get_settings()
    origin = settings.frontend_base_url or settings.cors_origins[0]
    return str(origin).rstrip("/")


def _request(row: dict[str, Any]) -> AccessRequest:
    return AccessRequest(
        id=row["id"],
        role=row["role"],
        email=row["email"],
        status=row["status"],
        restaurant_id=row["restaurant_id"],
        restaurant_name=row["restaurant_name"],
        requested_by_email=row["requested_by_email"],
        decided_by_email=row["decided_by_email"],
        decided_at=row["decided_at"],
        created_at=row["created_at"],
        invite_expires_at=row["invite_expires_at"],
        invite_accepted_at=row["invite_accepted_at"],
        requester_name=row["requester_name"],
        city=row["city"],
        pos=row["pos"],
        website=row["website"],
        note=row["note"],
    )


def _transaction[T](db: Session, action: Callable[[], T]) -> T:
    """Runs the action and commits, or rolls back everything it wrote."""
    try:
        result = action()
        db.commit()
    except AccessRequestError:
        db.rollback()
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        raise AccessRequestStorageError from exc
    return result


def _read(db: Session, request_id: UUID) -> AccessRequest:
    try:
        row = repository.get_request(db, request_id)
    except SQLAlchemyError as exc:
        raise AccessRequestStorageError from exc
    if row is None:
        raise AccessRequestNotFoundError
    return _request(row)


def list_requests(db: Session, status: str | None = None) -> list[AccessRequest]:
    """Every request, or those with this status: waiting ones first, oldest first."""
    try:
        return [_request(row) for row in repository.list_requests(db, status)]
    except SQLAlchemyError as exc:
        raise AccessRequestStorageError from exc


def list_restaurant_requests(db: Session, restaurant_id: UUID) -> list[AccessRequest]:
    """Lists kitchen-manager requests for one restaurant, including prior decisions."""
    try:
        rows = repository.list_restaurant_requests(db, restaurant_id)
        return [_request(row) for row in rows]
    except SQLAlchemyError as exc:
        raise AccessRequestStorageError from exc


def request_kitchen_manager(
    db: Session, *, owner_id: UUID, restaurant_id: UUID, email: str
) -> AccessRequest:
    """Queues a kitchen-manager invite for platform-admin approval; no link is issued yet."""
    normalized = email.strip().lower()

    def request() -> UUID:
        if invites_service.is_member(db, restaurant_id, normalized):
            raise AlreadyMemberError
        existing_id = repository.find_pending_manager_request(
            db, restaurant_id=restaurant_id, email=normalized
        )
        if existing_id is not None:
            return existing_id
        return repository.insert_request(
            db,
            role=KITCHEN_MANAGER,
            email=normalized,
            restaurant_id=restaurant_id,
            status="pending",
            requested_by=owner_id,
        )

    request_id = _transaction(db, request)
    return _read(db, request_id)


@dataclass(frozen=True)
class OwnerRequestForm:
    """What an owner sends from the landing page, already validated."""

    name: str
    email: str
    restaurant_name: str
    city: str
    pos: str
    website: str | None
    note: str | None
    # The hidden field people never see: anything in it means a bot filled in the form.
    honeypot: str = ""


@dataclass(frozen=True)
class SavedOwnerRequest:
    """A landing-page request that was saved, with what its "request received" email needs."""

    id: UUID
    email: str
    waitlist: bool


def allow_owner_request(db: Session, client_ip: str, *, limit: int, window_seconds: int) -> None:
    """Counts one landing-page request from this client IP. Raises TooManyRequestsError once it
    has sent ``limit`` requests in the window. Counted in PostgreSQL, so every server process
    shares the limit."""

    def take() -> bool:
        allowed = repository.take_attempt(
            db, f"owner-request-ip:{client_ip}", limit, window_seconds
        )
        repository.prune_expired_limits(db)
        return allowed

    if not _transaction(db, take):
        raise TooManyRequestsError


def request_owner_access(db: Session, form: OwnerRequestForm) -> SavedOwnerRequest | None:
    """Saves an owner's own request from the landing page for the powr team to answer: 'pending'
    for Toast restaurants, 'waitlist' for the others. Returns None when nothing was saved: a bot
    filled in the honeypot, or the email already has an account or a request that is waiting or
    approved. The caller answers the same either way, so nobody learns which emails are known
    and bots never learn they were caught."""
    if form.honeypot.strip():
        logger.info("Access request from the landing page dropped: honeypot filled in")
        return None
    normalized = form.email.strip().lower()
    waitlist = form.pos != TOAST

    def request() -> UUID | None:
        if repository.account_exists(db, normalized):
            return None
        if repository.find_owner_request(db, normalized) is not None:
            return None
        return repository.insert_owner_request(
            db,
            email=normalized,
            status="waitlist" if waitlist else "pending",
            requester_name=form.name,
            restaurant_name=form.restaurant_name,
            city=form.city,
            pos=form.pos,
            website=form.website or None,
            note=form.note or None,
        )

    request_id = _transaction(db, request)
    if request_id is None:
        return None
    return SavedOwnerRequest(
        id=request_id,
        email=normalized,
        waitlist=waitlist,
    )


def send_request_received(saved: SavedOwnerRequest) -> bool:
    """Tells the owner their request arrived and what happens next. Sent only for a request that
    was saved, so asking again while one waits sends nothing more.

    The email holds nothing the visitor typed: anyone can enter someone else's address, so
    repeating their name or restaurant would let a stranger send their own words from powr."""
    return send_email(saved.email, "request_received", {"waitlist": saved.waitlist})


def _send_invite(created: invites_service.CreatedInvite, restaurant_name: str | None) -> bool:
    invite_url = _app_url() + ACCEPT_PATH + quote(created.token)
    if created.role == OWNER:
        valid_days = invites_service.OWNER_INVITE_VALID_HOURS // 24
        data = {"invite_url": invite_url, "valid_days": valid_days}
        return send_email(created.email, "owner_invite", data)
    data = {
        "invite_url": invite_url,
        "restaurant_name": restaurant_name,
        "valid_hours": invites_service.INVITE_VALID_HOURS,
    }
    return send_email(created.email, "invite", data)


def _issue(db: Session, row: dict[str, Any]) -> invites_service.CreatedInvite:
    """Writes a new link for an approved request; the old one, if any, stops working."""
    if row["invite_id"] is not None:
        invites_service.cancel_invite(db, row["invite_id"])
    created = invites_service.issue_invite(
        db, email=row["email"], role=row["role"], restaurant_id=row["restaurant_id"]
    )
    repository.set_invite(db, row["id"], created.invite_id)
    return created


def _sent(db: Session, request_id: UUID, created: invites_service.CreatedInvite) -> Decision:
    request = _read(db, request_id)
    return Decision(request=request, email_sent=_send_invite(created, request.restaurant_name))


def invite_owner(db: Session, *, admin_id: UUID, email: str) -> Decision:
    """An admin invites an owner by email: the request is approved at once and the link sent.
    If the person already asked (e.g. on the landing page), that request is the one approved;
    if they were invited before, they get a new link and the old one stops working."""
    normalized = email.strip().lower()

    def invite() -> tuple[UUID, invites_service.CreatedInvite]:
        if repository.account_exists(db, normalized):
            raise AccountAlreadyExistsError
        found = repository.find_owner_request(db, normalized)
        if found is None:
            request_id = repository.insert_request(
                db,
                role=OWNER,
                email=normalized,
                restaurant_id=None,
                status="approved",
                requested_by=admin_id,
                decided_by=admin_id,
            )
        else:
            request_id = found["id"]
            if found["status"] != "approved":
                repository.decide(db, request_id, status="approved", decided_by=admin_id)
        row = repository.lock_request(db, request_id)
        if row is None:  # pragma: no cover - the row was just written or locked
            raise AccessRequestNotFoundError
        return request_id, _issue(db, row)

    request_id, created = _transaction(db, invite)
    return _sent(db, request_id, created)


def _lock_open(db: Session, request_id: UUID) -> dict[str, Any]:
    row = repository.lock_request(db, request_id)
    if row is None:
        raise AccessRequestNotFoundError
    if row["status"] not in repository.OPEN_STATUSES:
        raise AlreadyDecidedError
    return row


def approve(db: Session, *, admin_id: UUID, request_id: UUID) -> Decision:
    """Approves a waiting request and sends the person their invite link."""

    def approve_it() -> invites_service.CreatedInvite:
        row = _lock_open(db, request_id)
        if row["role"] == OWNER and repository.account_exists(db, row["email"]):
            raise AccountAlreadyExistsError
        repository.decide(db, request_id, status="approved", decided_by=admin_id)
        return _issue(db, row)

    created = _transaction(db, approve_it)
    return _sent(db, request_id, created)


def decline(db: Session, *, admin_id: UUID, request_id: UUID) -> Decision:
    """Declines a waiting request and sends a polite email: to the person who asked for an owner
    account, or to the owner whose kitchen-manager invite it was."""

    def decline_it() -> dict[str, Any]:
        row = _lock_open(db, request_id)
        repository.decide(db, request_id, status="declined", decided_by=admin_id)
        return row

    row = _transaction(db, decline_it)
    request = _read(db, request_id)
    if row["role"] == OWNER:
        sent = send_email(request.email, "access_declined", {})
        return Decision(request=request, email_sent=sent)
    owner_email = repository.user_email(db, row["requested_by"]) if row["requested_by"] else None
    if owner_email is None:
        return Decision(request=request, email_sent=False)
    data = {"invitee_email": request.email, "restaurant_name": request.restaurant_name}
    return Decision(request=request, email_sent=send_email(owner_email, "invite_declined", data))


def resend(db: Session, *, request_id: UUID) -> Decision:
    """Sends an approved request a new link; the old one stops working."""

    def resend_it() -> invites_service.CreatedInvite:
        row = repository.lock_request(db, request_id)
        if row is None:
            raise AccessRequestNotFoundError
        if row["status"] != "approved":
            raise NotApprovedError
        if row["invite_accepted_at"] is not None:
            raise InviteAlreadyUsedError
        return _issue(db, row)

    created = _transaction(db, resend_it)
    return _sent(db, request_id, created)
