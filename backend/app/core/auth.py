# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Authorization: who is calling, which restaurant they act for, and what they may do.

Every endpoint that touches restaurant data takes CurrentUserDep (or OwnerDep) and scopes its
queries with user.restaurant_id. The restaurant is never read from the request body, query or
path, so a user cannot reach another restaurant's data by changing an id in the request.

A user can belong to no restaurant yet (right after sign-up) or to several. Endpoints that only
need the account (e.g. /api/auth/me) take SignedInUserDep, whose restaurant may be None.

An archived restaurant is never a current restaurant: its data stays in the database, but no
endpoint taking CurrentUserDep or OwnerDep can reach it.

Platform admins are powr team members (users.is_platform_admin, set by a script). Admin endpoints
take PlatformAdminDep, which answers 404 to everyone else so the endpoints stay hidden.
"""

from dataclasses import dataclass
from ipaddress import IPv4Address, IPv6Address, ip_address
from typing import Annotated, Any
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import hash_session_token, verify_session_token

OWNER = "owner"
KITCHEN_MANAGER = "kitchen_manager"

UNAUTHENTICATED_ERROR = "Not authenticated."
FORBIDDEN_ERROR = "You do not have permission to do this."
NO_RESTAURANT_ERROR = "Choose a restaurant to continue."
NOT_FOUND_ERROR = "Not Found"


@dataclass(frozen=True)
class SignedInUser:
    """The signed-in account. The restaurant fields are None when there is no current restaurant:
    the session never picked one, the user is no longer a member of it, or it was archived."""

    user_id: UUID
    email: str
    restaurant_id: UUID | None
    restaurant_name: str | None
    role: str | None
    is_platform_admin: bool = False
    session_version: int = 0


@dataclass(frozen=True)
class CurrentUser:
    """A signed-in user acting for their current restaurant."""

    user_id: UUID
    email: str
    restaurant_id: UUID
    restaurant_name: str
    role: str


def _unauthenticated() -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=UNAUTHENTICATED_ERROR)


def _session_ids(session_data: dict[str, Any]) -> tuple[UUID, UUID | None]:
    """The user id and current restaurant id the session holds, or 401 if they are malformed."""
    try:
        user_id = UUID(str(session_data["user_id"]))
        raw_restaurant_id = session_data.get("restaurant_id")
        restaurant_id = None if raw_restaurant_id is None else UUID(str(raw_restaurant_id))
    except (KeyError, ValueError) as error:
        raise _unauthenticated() from error
    return user_id, restaurant_id


def get_signed_in_user(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> SignedInUser:
    """Resolves the signed-in user from the session cookie, or returns 401.

    The cookie only identifies the user and their current restaurant. The membership and role are
    read from the database on every request, so a changed role, a removed membership or an
    archived restaurant takes effect on the next request, even for a session created before
    the change.
    """
    token = request.cookies.get(settings.session_cookie_name, "")
    session_data = verify_session_token(
        token=token,
        secret_key=settings.session_secret_key,
        max_age=settings.session_max_age_seconds,
    )
    if not session_data:
        raise _unauthenticated()
    user_id, restaurant_id = _session_ids(session_data)

    row = db.execute(
        text(
            """
            SELECT u.id AS user_id, u.email, u.is_platform_admin, u.session_version,
                   r.id AS restaurant_id, r.name AS restaurant_name,
                   rm.role
            FROM users u
            LEFT JOIN (
                restaurant_memberships rm
                JOIN restaurants r ON r.id = rm.restaurant_id AND r.archived_at IS NULL
            ) ON rm.user_id = u.id AND rm.restaurant_id = CAST(:restaurant_id AS UUID)
            WHERE u.id = :user_id
              AND NOT EXISTS (
                  SELECT 1
                  FROM revoked_sessions rs
                  WHERE rs.token_hash = :token_hash AND rs.expires_at > CURRENT_TIMESTAMP
              )
            """
        ),
        {
            "user_id": user_id,
            "restaurant_id": restaurant_id,
            "token_hash": hash_session_token(token),
        },
    ).first()
    session_version = session_data.get("session_version", 0)
    if row is None or session_version != row.session_version:
        raise _unauthenticated()

    return SignedInUser(
        user_id=row.user_id,
        email=row.email,
        restaurant_id=row.restaurant_id,
        restaurant_name=row.restaurant_name,
        role=row.role,
        is_platform_admin=row.is_platform_admin,
        session_version=row.session_version,
    )


SignedInUserDep = Annotated[SignedInUser, Depends(get_signed_in_user)]


def get_current_user(user: SignedInUserDep) -> CurrentUser:
    """The signed-in user and their current restaurant; 403 when there is no current restaurant,
    including when it was archived."""
    if user.restaurant_id is None or user.restaurant_name is None or user.role is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=NO_RESTAURANT_ERROR)
    return CurrentUser(
        user_id=user.user_id,
        email=user.email,
        restaurant_id=user.restaurant_id,
        restaurant_name=user.restaurant_name,
        role=user.role,
    )


CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]


def require_owner(user: CurrentUserDep) -> CurrentUser:
    """Lets only owners through; kitchen managers get 403."""
    if user.role != OWNER:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=FORBIDDEN_ERROR)
    return user


OwnerDep = Annotated[CurrentUser, Depends(require_owner)]


def require_platform_admin(user: SignedInUserDep) -> SignedInUser:
    """Lets only platform admins through. Anyone else gets 404, as if the endpoint didn't exist;
    an admin needs no current restaurant."""
    if not user.is_platform_admin:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=NOT_FOUND_ERROR)
    return user


PlatformAdminDep = Annotated[SignedInUser, Depends(require_platform_admin)]


def _parse_ip(value: str) -> IPv4Address | IPv6Address | None:
    try:
        return ip_address(value.strip())
    except ValueError:
        return None


def get_client_ip(request: Request, settings: Annotated[Settings, Depends(get_settings)]) -> str:
    """The client address the rate limits count against.

    The proxy's client IP header (CLIENT_IP_HEADER) is read only when the request comes straight
    from a trusted proxy, so a client that connects directly can't pick its own address.
    X-Forwarded-For is never read: Cloudflare appends to it, so its first entry is whatever the
    client sent.
    """
    peer = request.client.host if request.client and request.client.host else None
    if peer is None:
        return "unknown"
    peer_ip = _parse_ip(peer)
    if (
        settings.client_ip_header
        and peer_ip is not None
        and any(peer_ip in network for network in settings.trusted_proxy_ips)
    ):
        values = request.headers.getlist(settings.client_ip_header)
        if len(values) == 1 and "%" not in values[0]:
            client_ip = _parse_ip(values[0])
            if client_ip is not None:
                return str(client_ip)
    return peer


ClientIpDep = Annotated[str, Depends(get_client_ip)]


# Who may change recipes and ingredients. Remove KITCHEN_MANAGER to make these
# edits owner-only; everyone in the restaurant can still read them.
RECIPE_EDITOR_ROLES = frozenset({OWNER, KITCHEN_MANAGER})


def require_recipe_editor(user: CurrentUserDep) -> CurrentUser:
    """Lets only RECIPE_EDITOR_ROLES through; anyone else gets 403."""
    if user.role not in RECIPE_EDITOR_ROLES:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=FORBIDDEN_ERROR)
    return user


RecipeEditorDep = Annotated[CurrentUser, Depends(require_recipe_editor)]
