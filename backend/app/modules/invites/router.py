# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Invite endpoints: owners request kitchen-manager access; the powr team issues invite links.

A new person accepts with /accept (creates their account); someone who already has an account
logs in and uses /join (adds the restaurant to their account).
"""

import logging
from dataclasses import asdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.auth import OwnerDep, SignedInUserDep, get_client_ip
from app.core.database import get_db
from app.core.security import is_invite_accept_rate_limited, record_failed_invite_accept
from app.modules.access_requests import service as access_request_service
from app.modules.invites import service
from app.schemas.access_requests import AccessRequestResponse
from app.schemas.invites import (
    AcceptInviteRequest,
    AcceptInviteResponse,
    CreateInviteRequest,
    JoinInviteRequest,
    JoinInviteResponse,
    RevokeInviteResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/invites", tags=["invites"])
DbSession = Annotated[Session, Depends(get_db)]

ACCOUNT_EXISTS_ERROR = "This email already has a powr account. Log in to accept the invite."
ALREADY_MEMBER_ERROR = "This person is already a member of this restaurant."
ALREADY_JOINED_ERROR = "You are already a member of this restaurant."
INVALID_INVITE_ERROR = "This invite link is invalid, expired or already used."
INVALID_JOIN_ERROR = (
    "This invite link is invalid, expired, already used or was sent to another email."
)
NOT_FOUND_ERROR = "Invite not found."
STORAGE_ERROR = "Could not process the invite. Try again."
RATE_LIMIT_ERROR = "Too many invalid invite links. Please try again later."


def _storage_error(exc: service.InviteStorageError) -> HTTPException:
    logger.error("Database error while handling an invite", exc_info=exc)
    return HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, detail=STORAGE_ERROR)


def _access_request_error(exc: access_request_service.AccessRequestError) -> HTTPException:
    if isinstance(exc, access_request_service.AlreadyMemberError):
        return HTTPException(status.HTTP_409_CONFLICT, detail=ALREADY_MEMBER_ERROR)
    logger.error("Could not save kitchen-manager access request", exc_info=exc)
    return HTTPException(
        status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Could not process the access request. Try again.",
    )


@router.get("/requests", response_model=list[AccessRequestResponse])
def list_team_requests(user: OwnerDep, db: DbSession) -> list[AccessRequestResponse]:
    try:
        requests = access_request_service.list_restaurant_requests(db, user.restaurant_id)
    except access_request_service.AccessRequestError as exc:
        raise _access_request_error(exc) from exc
    return [AccessRequestResponse(**asdict(request)) for request in requests]


@router.post("", response_model=AccessRequestResponse, status_code=status.HTTP_201_CREATED)
def create_invite(
    payload: CreateInviteRequest, user: OwnerDep, db: DbSession
) -> AccessRequestResponse:
    try:
        request = access_request_service.request_kitchen_manager(
            db,
            owner_id=user.user_id,
            restaurant_id=user.restaurant_id,
            email=payload.email,
        )
    except access_request_service.AccessRequestError as exc:
        raise _access_request_error(exc) from exc

    logger.info(
        "Kitchen-manager access requested (request_id=%s, restaurant_id=%s)",
        request.id,
        user.restaurant_id,
    )
    return AccessRequestResponse(**asdict(request))


@router.delete("/{invite_id}", response_model=RevokeInviteResponse)
def revoke_invite(invite_id: UUID, user: OwnerDep, db: DbSession) -> RevokeInviteResponse:
    try:
        service.revoke_invite(db, restaurant_id=user.restaurant_id, invite_id=invite_id)
    except service.InviteNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND_ERROR) from exc
    except service.InviteStorageError as exc:
        raise _storage_error(exc) from exc

    logger.info("Invite revoked (invite_id=%s, restaurant_id=%s)", invite_id, user.restaurant_id)
    return RevokeInviteResponse()


@router.post("/accept", response_model=AcceptInviteResponse, status_code=status.HTTP_201_CREATED)
def accept_invite(
    payload: AcceptInviteRequest, request: Request, db: DbSession
) -> AcceptInviteResponse:
    """Public: the invited person is not logged in yet. The token is the proof of the invite.

    Failed attempts with an unknown, expired or used link are counted per client IP, and that IP
    is refused for a while once it reaches the limit, so links cannot be guessed by brute force.
    """
    client_ip = get_client_ip(request)
    if is_invite_accept_rate_limited(client_ip):
        logger.warning("Invite accept rate-limited")
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail=RATE_LIMIT_ERROR)
    try:
        accepted = service.accept_invite(
            db,
            token=payload.token,
            password=payload.password,
            eula_accepted=payload.eula_accepted,
            eula_version=payload.eula_version,
        )
    except service.InvitePolicyError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except service.InvalidInviteError as exc:
        failures = record_failed_invite_accept(client_ip)
        logger.warning("Invalid invite link used (failed attempts from this client: %s)", failures)
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=INVALID_INVITE_ERROR) from exc
    except service.AccountAlreadyExistsError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=ACCOUNT_EXISTS_ERROR) from exc
    except service.InviteStorageError as exc:
        raise _storage_error(exc) from exc

    logger.info(
        "Invite accepted (user_id=%s, restaurant_id=%s, role=%s)",
        accepted.user_id,
        accepted.restaurant_id,
        accepted.role,
    )
    return AcceptInviteResponse(
        user_id=accepted.user_id,
        restaurant_id=accepted.restaurant_id,
        email=accepted.email,
        role=accepted.role,
    )


@router.post("/join", response_model=JoinInviteResponse, status_code=status.HTTP_201_CREATED)
def join_restaurant(
    payload: JoinInviteRequest, request: Request, user: SignedInUserDep, db: DbSession
) -> JoinInviteResponse:
    """For a signed-in user: accept an invite sent to their email and join that restaurant.

    The session keeps its current restaurant; the user switches with
    PUT /api/auth/current-restaurant. Invalid links count towards the same per-IP limit as /accept.
    """
    client_ip = get_client_ip(request)
    if is_invite_accept_rate_limited(client_ip):
        logger.warning("Invite join rate-limited")
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail=RATE_LIMIT_ERROR)
    try:
        joined = service.join_invite(
            db, token=payload.token, user_id=user.user_id, email=user.email
        )
    except service.InvalidInviteError as exc:
        failures = record_failed_invite_accept(client_ip)
        logger.warning(
            "Invalid invite link used to join (failed attempts from this client: %s)", failures
        )
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=INVALID_JOIN_ERROR) from exc
    except service.AlreadyMemberError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=ALREADY_JOINED_ERROR) from exc
    except service.InviteStorageError as exc:
        raise _storage_error(exc) from exc

    logger.info(
        "Invite accepted by an existing account (user_id=%s, restaurant_id=%s, role=%s)",
        joined.user_id,
        joined.restaurant_id,
        joined.role,
    )
    return JoinInviteResponse(restaurant_id=joined.restaurant_id, role=joined.role)
