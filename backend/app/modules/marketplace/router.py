# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Marketplace endpoints: browse vendors near the restaurant, compare their prices and add
one to the restaurant's own vendors.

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
from app.modules.marketplace import add_service, service
from app.modules.vendors import service as vendors_service
from app.schemas.marketplace import (
    AddToMyVendorsPayload,
    AddToMyVendorsResponse,
    MarketplaceVendorResponse,
    PriceComparisonResponse,
)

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
SAVE_ERROR = "Could not add the vendor. Try again."


def _raise_http_error(exc: service.MarketplaceError | vendors_service.VendorError) -> NoReturn:
    if isinstance(exc, service.AddressRequiredError):
        raise HTTPException(status.HTTP_409_CONFLICT, detail=ADDRESS_REQUIRED_ERROR) from exc
    if isinstance(exc, add_service.MarketplaceVendorNotFoundError):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_IN_AREA_ERROR) from exc
    if isinstance(exc, add_service.InvalidAddError):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    if isinstance(exc, vendors_service.VendorConflictError):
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
