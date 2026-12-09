# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Restaurant endpoints.

/api/restaurants is about the signed-in account: any signed-in user creates a restaurant (and
becomes its owner) and lists the restaurants they own, even without a current restaurant.

/api/restaurant is the session's current restaurant: everyone in it reads it; only its owners
change its details or address, archive it, and manage its members. The restaurant always comes
from the session, never from the request, so an owner switches restaurants with
PUT /api/auth/current-restaurant to manage another one.
"""

import logging
from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.auth import CurrentUserDep, OwnerDep, SignedInUserDep
from app.core.database import get_db
from app.modules.restaurants import service
from app.modules.restaurants.regions import COUNTRIES
from app.schemas.restaurants import (
    AddressPayload,
    AddressResponse,
    ArchiveRestaurantResponse,
    CountryResponse,
    CreateRestaurantRequest,
    MemberResponse,
    RegionResponse,
    RemoveMemberResponse,
    RestaurantResponse,
    UpdateMemberRequest,
    UpdateRestaurantRequest,
)

logger = logging.getLogger(__name__)

current_restaurant = APIRouter(prefix="/api/restaurant", tags=["restaurant"])
owned_restaurants = APIRouter(prefix="/api/restaurants", tags=["restaurant"])
DbSession = Annotated[Session, Depends(get_db)]

NOT_FOUND_ERROR = "Restaurant not found."
MEMBER_NOT_FOUND_ERROR = "Member not found."
LAST_OWNER_ERROR = "A restaurant needs at least one owner. Make someone else an owner first."
STORAGE_ERROR = "Could not reach the restaurant details. Try again."


def _raise_http_error(exc: service.RestaurantError) -> NoReturn:
    # The service already logged database errors with a summary that leaves out the row.
    if isinstance(exc, service.InvalidRestaurantError):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    if isinstance(exc, service.RestaurantNotFoundError):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND_ERROR) from exc
    if isinstance(exc, service.MemberNotFoundError):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=MEMBER_NOT_FOUND_ERROR) from exc
    if isinstance(exc, service.LastOwnerError):
        raise HTTPException(status.HTTP_409_CONFLICT, detail=LAST_OWNER_ERROR) from exc
    raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, detail=STORAGE_ERROR) from exc


def _response(restaurant: service.Restaurant) -> RestaurantResponse:
    address = restaurant.address
    return RestaurantResponse(
        id=restaurant.id,
        name=restaurant.name,
        address=None
        if address is None
        else AddressResponse(
            address_line1=address.line1,
            address_line2=address.line2,
            city=address.city,
            region=address.region,
            postal_code=address.postal_code,
            country=address.country,
        ),
        phone_number=restaurant.phone_number,
        time_zone=restaurant.time_zone,
        currency=restaurant.currency,
        onboarding_completed_at=restaurant.onboarding_completed_at,
        pos_connected=restaurant.pos_connected,
    )


def _member_response(member: service.Member) -> MemberResponse:
    return MemberResponse(
        user_id=member.user_id,
        email=member.email,
        first_name=member.first_name,
        last_name=member.last_name,
        role=member.role,
    )


@owned_restaurants.post("", response_model=RestaurantResponse, status_code=status.HTTP_201_CREATED)
def create_restaurant(
    payload: CreateRestaurantRequest, user: SignedInUserDep, db: DbSession
) -> RestaurantResponse:
    """Creates a restaurant owned by the signed-in user. The session keeps its current
    restaurant; the user switches to the new one with PUT /api/auth/current-restaurant."""
    try:
        restaurant = service.create_restaurant(
            db,
            user_id=user.user_id,
            name=payload.name,
            time_zone=payload.time_zone,
            currency=payload.currency,
            phone_number=payload.phone_number,
        )
    except service.RestaurantError as exc:
        _raise_http_error(exc)
    logger.info("Restaurant created (restaurant_id=%s, user_id=%s)", restaurant.id, user.user_id)
    return _response(restaurant)


@owned_restaurants.get("", response_model=list[RestaurantResponse])
def list_owned_restaurants(user: SignedInUserDep, db: DbSession) -> list[RestaurantResponse]:
    """The active restaurants the signed-in user owns, oldest first. Archived ones are left out,
    and so are restaurants where the user is a kitchen manager."""
    try:
        restaurants = service.list_owned_restaurants(db, user_id=user.user_id)
    except service.RestaurantError as exc:
        _raise_http_error(exc)
    return [_response(restaurant) for restaurant in restaurants]


@current_restaurant.get("", response_model=RestaurantResponse)
def get_restaurant(user: CurrentUserDep, db: DbSession) -> RestaurantResponse:
    try:
        return _response(service.get_restaurant(db, user.restaurant_id))
    except service.RestaurantError as exc:
        _raise_http_error(exc)


@current_restaurant.patch("", response_model=RestaurantResponse)
def update_restaurant(
    payload: UpdateRestaurantRequest, user: OwnerDep, db: DbSession
) -> RestaurantResponse:
    """Changes the details sent (name, phone number, time zone, currency). Owner only."""
    changes = payload.model_dump(exclude_unset=True)
    try:
        restaurant = service.update_restaurant(db, user.restaurant_id, changes)
    except service.RestaurantError as exc:
        _raise_http_error(exc)
    logger.info(
        "Restaurant details saved (restaurant_id=%s, fields=%s)",
        user.restaurant_id,
        ",".join(sorted(changes)),
    )
    return _response(restaurant)


@current_restaurant.delete("", response_model=ArchiveRestaurantResponse)
def archive_restaurant(user: OwnerDep, db: DbSession) -> ArchiveRestaurantResponse:
    """Archives the current restaurant instead of deleting it: its data stays in the database,
    but no one can pick it, read it or change it through the API any more. Owner only."""
    try:
        service.archive_restaurant(db, user.restaurant_id)
    except service.RestaurantError as exc:
        _raise_http_error(exc)
    logger.info(
        "Restaurant archived (restaurant_id=%s, user_id=%s)", user.restaurant_id, user.user_id
    )
    return ArchiveRestaurantResponse()


@current_restaurant.put("/address", response_model=RestaurantResponse)
def update_address(payload: AddressPayload, user: OwnerDep, db: DbSession) -> RestaurantResponse:
    """Replaces the restaurant's whole address; postal and state codes come back standardized.
    Owner only, like the other restaurant-wide settings: the address decides which vendors the
    whole restaurant sees in the marketplace."""
    address = service.Address(
        line1=payload.address_line1,
        line2=payload.address_line2,
        city=payload.city,
        region=payload.region,
        postal_code=payload.postal_code,
        country=payload.country,
    )
    try:
        restaurant = service.update_address(db, user.restaurant_id, address)
    except service.RestaurantError as exc:
        _raise_http_error(exc)
    logger.info("Restaurant address saved (restaurant_id=%s)", user.restaurant_id)
    return _response(restaurant)


@current_restaurant.get("/members", response_model=list[MemberResponse])
def list_members(user: OwnerDep, db: DbSession) -> list[MemberResponse]:
    """The current restaurant's members, oldest first. Owner only."""
    try:
        members = service.list_members(db, user.restaurant_id)
    except service.RestaurantError as exc:
        _raise_http_error(exc)
    return [_member_response(member) for member in members]


@current_restaurant.patch("/members/{user_id}", response_model=MemberResponse)
def change_member_role(
    user_id: UUID, payload: UpdateMemberRequest, user: OwnerDep, db: DbSession
) -> MemberResponse:
    """Makes a member an owner or a kitchen manager. Demoting the last owner gets 409. Owner
    only; the change applies to the member's next request."""
    try:
        member = service.change_member_role(db, user.restaurant_id, user_id, payload.role)
    except service.RestaurantError as exc:
        _raise_http_error(exc)
    logger.info(
        "Member role changed (restaurant_id=%s, user_id=%s, role=%s, changed_by=%s)",
        user.restaurant_id,
        user_id,
        member.role,
        user.user_id,
    )
    return _member_response(member)


@current_restaurant.delete("/members/{user_id}", response_model=RemoveMemberResponse)
def remove_member(user_id: UUID, user: OwnerDep, db: DbSession) -> RemoveMemberResponse:
    """Removes a member from the current restaurant; their account stays. Removing the last
    owner gets 409. Owner only; the member loses access on their next request."""
    try:
        service.remove_member(db, user.restaurant_id, user_id)
    except service.RestaurantError as exc:
        _raise_http_error(exc)
    logger.info(
        "Member removed (restaurant_id=%s, user_id=%s, removed_by=%s)",
        user.restaurant_id,
        user_id,
        user.user_id,
    )
    return RemoveMemberResponse()


@current_restaurant.get("/countries", response_model=list[CountryResponse])
def list_countries() -> list[CountryResponse]:
    """The countries a restaurant can be in, with their states or provinces."""
    return [
        CountryResponse(
            code=code,
            name=country.name,
            region_label=country.region_label,
            postal_label=country.postal_label,
            regions=[RegionResponse(code=r, name=name) for r, name in country.regions.items()],
        )
        for code, country in COUNTRIES.items()
    ]


router = APIRouter()
router.include_router(owned_restaurants)
router.include_router(current_restaurant)
