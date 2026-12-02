# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Marketplace endpoints: browse vendors near the restaurant, compare their prices, add one
to the restaurant's own vendors, and review marketplace price changes of copied items.

Behind the page_inventory flag, like the Vendors page the marketplace lives on.
"""

import logging
from dataclasses import asdict
from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.auth import CurrentUserDep
from app.core.database import get_db
from app.core.feature_flags import require_feature
from app.modules.marketplace import add_service, price_service, service
from app.modules.vendors import service as vendors_service
from app.schemas.marketplace import (
    AddToMyVendorsPayload,
    AddToMyVendorsResponse,
    MarketplaceVendorResponse,
    PriceChangeResponse,
    PriceComparisonResponse,
    ReviewPriceChangesPayload,
    ReviewPriceChangesResponse,
)
from app.schemas.recipes import IngredientResponse

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/marketplace",
    tags=["marketplace"],
    dependencies=[Depends(require_feature("page_inventory"))],
)
DbSession = Annotated[Session, Depends(get_db)]

ADDRESS_REQUIRED_ERROR = "Add your restaurant's address in Settings to see vendors near you."
STORAGE_ERROR = "Could not load the marketplace. Try again."
NOT_IN_AREA_ERROR = "This vendor is not in the marketplace for your area."
SAVE_ERROR = "Could not save your vendors. Try again."
CHANGE_GONE_ERROR = "This price change was already reviewed. Refresh the list."


def _raise_http_error(exc: service.MarketplaceError | vendors_service.VendorError) -> NoReturn:
    if isinstance(exc, service.AddressRequiredError):
        raise HTTPException(status.HTTP_409_CONFLICT, detail=ADDRESS_REQUIRED_ERROR) from exc
    if isinstance(exc, add_service.MarketplaceVendorNotFoundError):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_IN_AREA_ERROR) from exc
    if isinstance(exc, price_service.PriceChangeNotFoundError):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=CHANGE_GONE_ERROR) from exc
    if isinstance(exc, add_service.InvalidAddError | price_service.PriceUpdateNotAllowedError):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    if isinstance(exc, add_service.AddConflictError | vendors_service.VendorConflictError):
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    if isinstance(exc, vendors_service.VendorError):
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, detail=SAVE_ERROR) from exc
    logger.error("Database error while reading the marketplace", exc_info=exc)
    raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, detail=STORAGE_ERROR) from exc


@router.get("/vendors", response_model=list[MarketplaceVendorResponse])
def browse_vendors(user: CurrentUserDep, db: DbSession) -> list[MarketplaceVendorResponse]:
    """Vendors that deliver to the restaurant's postal code, with what they sell."""
    try:
        vendors = service.browse_vendors(db, user.restaurant_id)
    except service.MarketplaceError as exc:
        _raise_http_error(exc)
    return [MarketplaceVendorResponse.model_validate(asdict(v)) for v in vendors]


@router.get("/products", response_model=list[PriceComparisonResponse])
def compare_prices(
    user: CurrentUserDep,
    db: DbSession,
    q: Annotated[str, Query(min_length=1, max_length=100, description="e.g. feta")],
) -> list[PriceComparisonResponse]:
    """Quotes and reference prices whose name contains q, cheapest per kg, L or each first."""
    if not q.strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="q: Enter a search.")
    try:
        rows = service.compare_prices(db, user.restaurant_id, q)
    except service.MarketplaceError as exc:
        _raise_http_error(exc)
    return [PriceComparisonResponse.model_validate(asdict(r)) for r in rows]


@router.get(
    "/vendors/{marketplace_vendor_id}/my-ingredients", response_model=list[IngredientResponse]
)
def matching_ingredients(
    marketplace_vendor_id: UUID, user: CurrentUserDep, db: DbSession
) -> list[IngredientResponse]:
    """The restaurant's active ingredients named like one of the vendor's products (any
    capitals), for the Add dialog to choose them."""
    try:
        found = add_service.matching_ingredients(db, user.restaurant_id, marketplace_vendor_id)
    except service.MarketplaceError as exc:
        _raise_http_error(exc)
    return [IngredientResponse(**asdict(i), unit_cost=i.unit_cost) for i in found]


@router.post("/vendors/{marketplace_vendor_id}/add", response_model=AddToMyVendorsResponse)
def add_to_my_vendors(
    marketplace_vendor_id: UUID,
    payload: AddToMyVendorsPayload,
    user: CurrentUserDep,
    db: DbSession,
) -> AddToMyVendorsResponse:
    """Copies the vendor and the chosen products into the restaurant's vendors. Adding a vendor
    that was already added puts the new products into the existing copy."""
    choices = [
        add_service.ProductChoice(p.marketplace_product_id, p.ingredient_id)
        for p in payload.products
    ]
    try:
        result = add_service.add_to_my_vendors(
            db, user.restaurant_id, marketplace_vendor_id, choices
        )
    except (service.MarketplaceError, vendors_service.VendorError) as exc:
        _raise_http_error(exc)
    return AddToMyVendorsResponse(
        vendor=result.vendor,
        created_vendor=result.created_vendor,
        added_items=list(result.added_items),
        already_added_product_ids=list(result.already_added_product_ids),
    )


@router.get("/price-changes", response_model=list[PriceChangeResponse])
def list_price_changes(
    user: CurrentUserDep, db: DbSession, vendor_id: UUID | None = None
) -> list[PriceChangeResponse]:
    """Copied items whose marketplace price changed since it was last seen; one vendor's only
    when vendor_id is given."""
    try:
        changes = price_service.list_price_changes(db, user.restaurant_id, vendor_id=vendor_id)
    except (service.MarketplaceError, vendors_service.VendorError) as exc:
        _raise_http_error(exc)
    return [PriceChangeResponse.model_validate(asdict(c)) for c in changes]


@router.post("/price-changes/update", response_model=ReviewPriceChangesResponse)
def update_prices(
    payload: ReviewPriceChangesPayload, user: CurrentUserDep, db: DbSession
) -> ReviewPriceChangesResponse:
    """Update: the items take the marketplace pack and price."""
    try:
        count = price_service.update_prices(db, user.restaurant_id, payload.vendor_item_ids)
    except (service.MarketplaceError, vendors_service.VendorError) as exc:
        _raise_http_error(exc)
    return ReviewPriceChangesResponse(updated_count=count)


@router.post("/price-changes/dismiss", response_model=ReviewPriceChangesResponse)
def dismiss_changes(
    payload: ReviewPriceChangesPayload, user: CurrentUserDep, db: DbSession
) -> ReviewPriceChangesResponse:
    """Dismiss: the items keep their own price and the changes stop showing."""
    try:
        count = price_service.dismiss_changes(db, user.restaurant_id, payload.vendor_item_ids)
    except (service.MarketplaceError, vendors_service.VendorError) as exc:
        _raise_http_error(exc)
    return ReviewPriceChangesResponse(updated_count=count)
