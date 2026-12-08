# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Restaurant endpoints: read the signed-in user's restaurant and save its address."""

import logging
from typing import Annotated, NoReturn

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.auth import CurrentUserDep, OwnerDep
from app.core.database import get_db
from app.modules.restaurants import service
from app.modules.restaurants.regions import COUNTRIES
from app.schemas.restaurants import (
    AddressPayload,
    AddressResponse,
    CountryResponse,
    RegionResponse,
    RestaurantResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/restaurant", tags=["restaurant"])
DbSession = Annotated[Session, Depends(get_db)]

NOT_FOUND_ERROR = "Restaurant not found."
STORAGE_ERROR = "Could not reach the restaurant details. Try again."


def _raise_http_error(exc: service.RestaurantError) -> NoReturn:
    if isinstance(exc, service.InvalidAddressError):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    if isinstance(exc, service.RestaurantNotFoundError):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND_ERROR) from exc
    logger.error("Database error while handling the restaurant", exc_info=exc)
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
        pos_connected=restaurant.pos_connected,
    )


@router.get("", response_model=RestaurantResponse)
def get_restaurant(user: CurrentUserDep, db: DbSession) -> RestaurantResponse:
    try:
        return _response(service.get_restaurant(db, user.restaurant_id))
    except service.RestaurantError as exc:
        _raise_http_error(exc)


@router.put("/address", response_model=RestaurantResponse)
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


@router.get("/countries", response_model=list[CountryResponse])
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
