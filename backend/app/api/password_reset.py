# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Public password recovery endpoints."""

import logging

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, Response, status
from sqlalchemy.exc import SQLAlchemyError

from app.api.auth import AppSettings, DbSession, clear_session_cookie
from app.core.logging_config import describe_database_error
from app.modules.auth import reset_service
from app.modules.auth.service import normalize_email
from app.schemas.auth import ForgotPasswordRequest, ForgotPasswordResponse, ResetPasswordRequest

router = APIRouter(prefix="/api/auth", tags=["auth"])
logger = logging.getLogger(__name__)
INVALID_LINK = "This reset link is invalid or has expired."
RATE_LIMITED = "Too many reset attempts. Please try again later."


def _client_ip(request: Request) -> str:
    # Use the ASGI client IP, including forwarded values only if the server trusts the proxy.
    return request.client.host if request.client else "unknown"


def _storage_error(error: SQLAlchemyError) -> HTTPException:
    logger.error("Password reset database error (%s)", describe_database_error(error))
    return HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Please try again later.")


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: DbSession,
    settings: AppSettings,
) -> ForgotPasswordResponse:
    email = normalize_email(payload.email)
    try:
        if reset_service.allow_reset_request(db, email, _client_ip(request), settings):
            background_tasks.add_task(
                reset_service.issue_reset_email, request.app.state.session_factory, email, settings
            )
    except SQLAlchemyError as exc:
        raise _storage_error(exc) from None
    return ForgotPasswordResponse()


@router.post("/reset-password", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    response: Response,
    db: DbSession,
    settings: AppSettings,
) -> None:
    try:
        if not reset_service.allow_reset_submission(db, _client_ip(request), settings):
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, RATE_LIMITED)
        reset_service.reset_password(db, payload.token, payload.password)
    except reset_service.InvalidPasswordResetError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, INVALID_LINK) from exc
    except reset_service.ResetPasswordPolicyError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    except SQLAlchemyError as exc:
        raise _storage_error(exc) from None
    clear_session_cookie(response, settings)
