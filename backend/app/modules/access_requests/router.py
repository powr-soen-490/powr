# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""The powr team's Access requests endpoints (issue #220): invite an owner, list requests, and
approve, decline or resend. Only platform admins reach them; anyone else gets 404.

public_router holds the one endpoint anyone may call: an owner asking for access from the
landing page (issue #234)."""

import logging
from dataclasses import asdict
from typing import Annotated, Literal, NoReturn
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    Request,
    Response,
    status,
)
from sqlalchemy.orm import Session

from app.core.auth import PlatformAdminDep
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.modules.access_requests import service
from app.schemas.access_requests import (
    AccessDecisionResponse,
    AccessRequestResponse,
    InviteOwnerRequest,
    OwnerAccessRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/admin/access-requests", tags=["access requests"])
public_router = APIRouter(prefix="/api/access-requests", tags=["access requests"])

DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]
StatusFilter = Literal["pending", "approved", "declined", "waitlist"]

_ERRORS: dict[type[service.AccessRequestError], tuple[int, str]] = {
    service.AccessRequestNotFoundError: (status.HTTP_404_NOT_FOUND, "Access request not found."),
    service.AlreadyDecidedError: (
        status.HTTP_409_CONFLICT,
        "This request was already approved or declined.",
    ),
    service.NotApprovedError: (
        status.HTTP_409_CONFLICT,
        "Only an approved request has an invite to resend.",
    ),
    service.InviteAlreadyUsedError: (
        status.HTTP_409_CONFLICT,
        "This invite was already used, so there is nothing to resend.",
    ),
    service.AccountAlreadyExistsError: (
        status.HTTP_409_CONFLICT,
        "This email already has a powr account. They can log in and add their restaurant.",
    ),
    service.TooManyRequestsError: (
        status.HTTP_429_TOO_MANY_REQUESTS,
        "Too many requests. Please try again later.",
    ),
    service.AccessRequestStorageError: (
        status.HTTP_500_INTERNAL_SERVER_ERROR,
        "Could not save the access request. Please try again.",
    ),
}


def _raise(exc: service.AccessRequestError) -> NoReturn:
    code, detail = _ERRORS[type(exc)]
    raise HTTPException(status_code=code, detail=detail) from exc


def _decision(decision: service.Decision) -> AccessDecisionResponse:
    return AccessDecisionResponse(
        request=AccessRequestResponse(**asdict(decision.request)),
        email_sent=decision.email_sent,
    )


@public_router.post("", status_code=status.HTTP_202_ACCEPTED, response_class=Response)
def request_access(
    payload: OwnerAccessRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: DbSession,
    settings: AppSettings,
) -> Response:
    """An owner asks for access from the landing page. The answer is the same 202 whether the
    request was saved, the email already has an account or a request, or a bot filled in the
    honeypot, so it never tells anyone which emails powr knows. Too many requests from one
    client IP get 429.

    The "request received" email goes out after the response, so a saved request answers as
    fast as one that was not."""
    # The ASGI client: the visitor's own IP, as uvicorn trusts the proxy's forwarded header
    # only from FORWARDED_ALLOW_IPS.
    client_ip = request.client.host if request.client else "unknown"
    form = service.OwnerRequestForm(
        name=payload.name,
        email=payload.email,
        restaurant_name=payload.restaurant_name,
        city=payload.city,
        pos=payload.pos,
        website=payload.website,
        note=payload.note,
        honeypot=payload.company_fax,
    )
    try:
        service.allow_owner_request(
            db,
            client_ip,
            limit=settings.access_request_ip_limit,
            window_seconds=settings.access_request_window_seconds,
        )
        saved = service.request_owner_access(db, form)
    except service.AccessRequestError as exc:
        _raise(exc)
    if saved is None:
        logger.info("Access request from the landing page not saved")
    else:
        logger.info("Access request from the landing page saved (request_id=%s)", saved.id)
        background_tasks.add_task(service.send_request_received, saved)
    return Response(status_code=status.HTTP_202_ACCEPTED)


@router.get("", response_model=list[AccessRequestResponse])
def list_access_requests(
    admin: PlatformAdminDep,
    db: DbSession,
    status_filter: Annotated[StatusFilter | None, Query(alias="status")] = None,
) -> list[AccessRequestResponse]:
    """Every request, or those with one status: waiting ones first, oldest first."""
    try:
        requests = service.list_requests(db, status_filter)
    except service.AccessRequestError as exc:
        _raise(exc)
    return [AccessRequestResponse(**asdict(request)) for request in requests]


@router.post(
    "/owner-invites", response_model=AccessDecisionResponse, status_code=status.HTTP_201_CREATED
)
def invite_owner(
    payload: InviteOwnerRequest, admin: PlatformAdminDep, db: DbSession
) -> AccessDecisionResponse:
    """Invites an owner by email: approved at once, with a one-time link valid for 7 days."""
    try:
        decision = service.invite_owner(db, admin_id=admin.user_id, email=payload.email)
    except service.AccessRequestError as exc:
        _raise(exc)
    logger.info(
        "Owner invited (request_id=%s, admin_id=%s, email_sent=%s)",
        decision.request.id,
        admin.user_id,
        decision.email_sent,
    )
    return _decision(decision)


@router.post("/{request_id}/approve", response_model=AccessDecisionResponse)
def approve(request_id: UUID, admin: PlatformAdminDep, db: DbSession) -> AccessDecisionResponse:
    try:
        decision = service.approve(db, admin_id=admin.user_id, request_id=request_id)
    except service.AccessRequestError as exc:
        _raise(exc)
    logger.info(
        "Access request approved (request_id=%s, admin_id=%s, email_sent=%s)",
        request_id,
        admin.user_id,
        decision.email_sent,
    )
    return _decision(decision)


@router.post("/{request_id}/decline", response_model=AccessDecisionResponse)
def decline(request_id: UUID, admin: PlatformAdminDep, db: DbSession) -> AccessDecisionResponse:
    try:
        decision = service.decline(db, admin_id=admin.user_id, request_id=request_id)
    except service.AccessRequestError as exc:
        _raise(exc)
    logger.info(
        "Access request declined (request_id=%s, admin_id=%s, email_sent=%s)",
        request_id,
        admin.user_id,
        decision.email_sent,
    )
    return _decision(decision)


@router.post("/{request_id}/resend", response_model=AccessDecisionResponse)
def resend(request_id: UUID, admin: PlatformAdminDep, db: DbSession) -> AccessDecisionResponse:
    """Sends a new link; the old one stops working."""
    try:
        decision = service.resend(db, request_id=request_id)
    except service.AccessRequestError as exc:
        _raise(exc)
    logger.info(
        "Access invite resent (request_id=%s, admin_id=%s, email_sent=%s)",
        request_id,
        admin.user_id,
        decision.email_sent,
    )
    return _decision(decision)
