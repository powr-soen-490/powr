# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Authentication endpoints: sign-up, login, logout, current session (/me) and picking the
session's current restaurant."""

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.auth import SignedInUser, SignedInUserDep, get_client_ip
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import (
    create_session_token,
    verify_session_token,
)
from app.modules.auth import service
from app.schemas.auth import (
    CurrentRestaurantRequest,
    LoginRequest,
    LoginResponse,
    LogoutResponse,
    MeResponse,
    RestaurantMembershipResponse,
    SignupRequest,
    SignupResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["auth"])

GENERIC_AUTH_ERROR = "Invalid email or password."
RATE_LIMIT_ERROR = "Too many failed login attempts. Please try again later."
RESTAURANT_NOT_FOUND_ERROR = "Restaurant not found."

DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]


def _storage_error(action: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail=f"An unexpected error occurred during {action}.",
    )


def _start_session(
    response: Response,
    settings: Settings,
    *,
    user_id: UUID,
    restaurant_id: UUID | None,
    role: str | None,
    session_version: int = 0,
) -> None:
    """Sign the session token for the user and set it as an HTTP-only cookie."""
    token = create_session_token(
        user_id=str(user_id),
        restaurant_id=None if restaurant_id is None else str(restaurant_id),
        role=role,
        secret_key=settings.session_secret_key,
        session_version=session_version,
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


def _create_account(db: Session, payload: SignupRequest) -> service.Account:
    """The new account, or HTTPException for a refused or failed sign-up."""
    try:
        return service.sign_up(
            db,
            email=payload.email,
            password=payload.password,
            first_name=payload.first_name,
            last_name=payload.last_name,
            phone_number=payload.phone_number,
            address=payload.address,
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
        raise _storage_error("sign-up") from exc


@router.post("/signup", response_model=SignupResponse, status_code=status.HTTP_201_CREATED)
def signup(
    payload: SignupRequest,
    response: Response,
    db: DbSession,
    settings: AppSettings,
) -> SignupResponse:
    account = _create_account(db, payload)
    _start_session(response, settings, user_id=account.user_id, restaurant_id=None, role=None)
    return SignupResponse(
        user_id=account.user_id,
        email=account.email,
        restaurant_id=None,
        role=None,
        first_name=payload.first_name.strip(),
        last_name=payload.last_name.strip(),
    )


def _refuse_if_rate_limited(db: Session, client_ip: str, email: str, settings: Settings) -> None:
    """HTTPException 429 when this client and email have too many recent failed logins."""
    try:
        rate_limited = service.login_is_rate_limited(
            db,
            client_ip=client_ip,
            email=email,
            max_attempts=settings.login_max_failed_attempts,
            window_seconds=settings.login_lockout_window_seconds,
        )
    except service.AuthStorageError as exc:
        raise _storage_error("login") from exc
    if rate_limited:
        logger.warning("Login rate limit exceeded (client_ip=%s)", client_ip)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=RATE_LIMIT_ERROR,
        )


def _log_failed_login(
    db: Session,
    exc: service.InvalidCredentialsError,
    client_ip: str,
    email: str,
    settings: Settings,
) -> int:
    """Count the failed attempt towards the rate limit, log it, and return the count."""
    try:
        failures = service.record_failed_login(
            db,
            client_ip=client_ip,
            email=email,
            window_seconds=settings.login_lockout_window_seconds,
        )
    except service.AuthStorageError as storage_error:
        raise _storage_error("login") from storage_error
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
    return failures


def _authenticate(
    db: Session, payload: LoginRequest, client_ip: str, email: str, settings: Settings
) -> service.Account:
    """The account for these credentials, or HTTPException after recording the failure: 429
    when this attempt reaches the limit, otherwise 401."""
    try:
        return service.authenticate(db, email=email, password=payload.password)
    except service.InvalidCredentialsError as exc:
        failures = _log_failed_login(db, exc, client_ip, email, settings)
        if failures >= settings.login_max_failed_attempts:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=RATE_LIMIT_ERROR,
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=GENERIC_AUTH_ERROR,
        ) from exc


@router.post("/login", response_model=LoginResponse, status_code=status.HTTP_200_OK)
def login(
    request: Request,
    payload: LoginRequest,
    response: Response,
    db: DbSession,
    settings: AppSettings,
) -> LoginResponse:
    normalized_email = service.normalize_email(payload.email)
    client_ip = get_client_ip(request, settings)

    _refuse_if_rate_limited(db, client_ip, normalized_email, settings)
    account = _authenticate(db, payload, client_ip, normalized_email, settings)

    try:
        service.clear_failed_logins(db, client_ip=client_ip, email=normalized_email)
    except service.AuthStorageError as exc:
        raise _storage_error("login") from exc
    _start_session(
        response,
        settings,
        user_id=account.user_id,
        restaurant_id=account.restaurant_id,
        role=account.role,
        session_version=account.session_version,
    )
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
        first_name=account.first_name,
        is_platform_admin=account.is_platform_admin,
    )


def _me_response(db: Session, user: SignedInUser) -> MeResponse:
    profile = service.get_profile(db, user_id=user.user_id)
    memberships = service.list_memberships(db, user_id=user.user_id)
    return MeResponse(
        user_id=user.user_id,
        email=user.email,
        restaurant_id=user.restaurant_id,
        restaurant_name=user.restaurant_name,
        role=user.role,
        is_platform_admin=user.is_platform_admin,
        first_name=profile.first_name,
        last_name=profile.last_name,
        phone_number=profile.phone_number,
        address=profile.address,
        restaurants=[
            RestaurantMembershipResponse(
                restaurant_id=membership.restaurant_id,
                restaurant_name=membership.restaurant_name,
                role=membership.role,
            )
            for membership in memberships
        ],
    )


@router.get("/me", response_model=MeResponse, status_code=status.HTTP_200_OK)
def get_me(user: SignedInUserDep, db: DbSession) -> MeResponse:
    """The signed-in user, also when they have no current restaurant (restaurant fields null)."""
    return _me_response(db, user)


@router.put("/current-restaurant", response_model=MeResponse, status_code=status.HTTP_200_OK)
def set_current_restaurant(
    payload: CurrentRestaurantRequest,
    request: Request,
    response: Response,
    user: SignedInUserDep,
    db: DbSession,
    settings: AppSettings,
) -> MeResponse:
    """Switches the session to another of the user's restaurants.

    A restaurant the user is not a member of gets 404, the same as one that does not exist. The
    old session token is revoked, so it can't be replayed to act for the previous restaurant.
    """
    try:
        membership = service.find_membership(
            db, user_id=user.user_id, restaurant_id=payload.restaurant_id
        )
    except service.NotAMemberError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=RESTAURANT_NOT_FOUND_ERROR
        ) from exc

    old_token = request.cookies.get(settings.session_cookie_name)
    if old_token:
        try:
            service.revoke_session(
                db, token=old_token, max_age_seconds=settings.session_max_age_seconds
            )
        except service.AuthStorageError as exc:
            raise _storage_error("restaurant switch") from exc
    _start_session(
        response,
        settings,
        user_id=user.user_id,
        restaurant_id=membership.restaurant_id,
        role=membership.role,
        session_version=user.session_version,
    )
    logger.info(
        "Current restaurant changed (user_id=%s, restaurant_id=%s, role=%s)",
        user.user_id,
        membership.restaurant_id,
        membership.role,
    )
    current = SignedInUser(
        user_id=user.user_id,
        email=user.email,
        restaurant_id=membership.restaurant_id,
        restaurant_name=membership.restaurant_name,
        role=membership.role,
        is_platform_admin=user.is_platform_admin,
        session_version=user.session_version,
    )
    return _me_response(db, current)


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
                raise _storage_error("logout") from exc
            logger.info("Logout succeeded (user_id=%s)", session_data["user_id"])
        else:
            logger.info("Logout called with expired or invalid session token")

    clear_session_cookie(response, settings)
    return LogoutResponse()


def clear_session_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        key=settings.session_cookie_name,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
    )
