# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Authentication endpoints: sign-up, login, logout, and current session (/me)."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.auth import CurrentUserDep, get_client_ip
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import (
    create_session_token,
    verify_session_token,
)
from app.modules.auth import service
from app.schemas.auth import (
    LoginRequest,
    LoginResponse,
    LogoutResponse,
    MeResponse,
    SignupRequest,
    SignupResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["auth"])

GENERIC_AUTH_ERROR = "Invalid email or password."
RATE_LIMIT_ERROR = "Too many failed login attempts. Please try again later."

DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]


def _start_session(response: Response, account: service.Account, settings: Settings) -> None:
    """Sign the session token for the account and set it as an HTTP-only cookie."""
    token = create_session_token(
        user_id=str(account.user_id),
        restaurant_id=str(account.restaurant_id),
        role=account.role,
        secret_key=settings.session_secret_key,
    )
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=settings.session_max_age_seconds,
        path="/",
    )


@router.post("/signup", response_model=SignupResponse, status_code=status.HTTP_201_CREATED)
def signup(
    payload: SignupRequest,
    response: Response,
    db: DbSession,
    settings: AppSettings,
) -> SignupResponse:
    try:
        account = service.sign_up_owner(
            db,
            restaurant_name=payload.restaurant_name,
            email=payload.email,
            password=payload.password,
            eula_accepted=payload.eula_accepted,
            eula_version=payload.eula_version,
        )
    except service.SignupPolicyError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except service.AccountExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to complete sign-up with the provided credentials.",
        ) from exc
    except service.AuthStorageError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred during sign-up.",
        ) from exc

    _start_session(response, account, settings)
    return SignupResponse(
        user_id=account.user_id,
        restaurant_id=account.restaurant_id,
        restaurant_name=account.restaurant_name or "",
        email=account.email,
        role=account.role,
    )


@router.post("/login", response_model=LoginResponse, status_code=status.HTTP_200_OK)
def login(
    request: Request,
    payload: LoginRequest,
    response: Response,
    db: DbSession,
    settings: AppSettings,
) -> LoginResponse:
    normalized_email = service.normalize_email(payload.email)
    client_ip = get_client_ip(request)

    try:
        rate_limited = service.login_is_rate_limited(
            db,
            client_ip=client_ip,
            email=normalized_email,
            max_attempts=settings.login_max_failed_attempts,
            window_seconds=settings.login_lockout_window_seconds,
        )
    except service.AuthStorageError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred during login.",
        ) from exc
    if rate_limited:
        logger.warning("Login rate limit exceeded (client_ip=%s)", client_ip)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=RATE_LIMIT_ERROR,
        )

    try:
        account = service.authenticate(db, email=normalized_email, password=payload.password)
    except service.InvalidCredentialsError as exc:
        try:
            failures = service.record_failed_login(
                db,
                client_ip=client_ip,
                email=normalized_email,
                window_seconds=settings.login_lockout_window_seconds,
            )
        except service.AuthStorageError as storage_error:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="An unexpected error occurred during login.",
            ) from storage_error
        if exc.user_id is None:
            logger.warning(
                "Login failed: unknown user (client_ip=%s, failed_attempts=%d)",
                client_ip,
                failures,
            )
        else:
            logger.warning(
                "Login failed: invalid password (user_id=%s, client_ip=%s, failed_attempts=%d)",
                exc.user_id,
                client_ip,
                failures,
            )
        if failures >= settings.login_max_failed_attempts:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=RATE_LIMIT_ERROR,
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=GENERIC_AUTH_ERROR,
        ) from exc

    try:
        service.clear_failed_logins(db, client_ip=client_ip, email=normalized_email)
    except service.AuthStorageError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred during login.",
        ) from exc
    _start_session(response, account, settings)
    logger.info(
        "Login succeeded (user_id=%s, restaurant_id=%s, role=%s)",
        account.user_id,
        account.restaurant_id,
        account.role,
    )
    return LoginResponse(
        user_id=account.user_id,
        restaurant_id=account.restaurant_id,
        email=account.email,
        role=account.role,
    )


@router.get("/me", response_model=MeResponse, status_code=status.HTTP_200_OK)
def get_me(user: CurrentUserDep) -> MeResponse:
    return MeResponse(
        user_id=user.user_id,
        restaurant_id=user.restaurant_id,
        restaurant_name=user.restaurant_name,
        email=user.email,
        role=user.role,
    )


@router.post("/logout", response_model=LogoutResponse, status_code=status.HTTP_200_OK)
def logout(
    request: Request,
    response: Response,
    db: DbSession,
    settings: AppSettings,
) -> LogoutResponse:
    token = request.cookies.get(settings.session_cookie_name)
    if token:
        session_data = verify_session_token(
            token=token,
            secret_key=settings.session_secret_key,
            max_age=settings.session_max_age_seconds,
        )
        if session_data and "user_id" in session_data:
            try:
                service.revoke_session(
                    db, token=token, max_age_seconds=settings.session_max_age_seconds
                )
            except service.AuthStorageError as exc:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="An unexpected error occurred during logout.",
                ) from exc
            logger.info("Logout succeeded (user_id=%s)", session_data["user_id"])
        else:
            logger.info("Logout called with expired or invalid session token")

    response.delete_cookie(
        key=settings.session_cookie_name,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
    )
    return LogoutResponse()
