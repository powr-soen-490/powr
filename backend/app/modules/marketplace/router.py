# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Marketplace endpoints: browse vendors near the restaurant and compare their prices.

Behind the page_inventory flag, like the Vendors page the marketplace lives on.
"""

import logging
from dataclasses import asdict
from typing import Annotated, NoReturn

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.auth import CurrentUserDep
from app.core.database import get_db
from app.core.feature_flags import require_feature
from app.modules.marketplace import service
from app.schemas.marketplace import MarketplaceVendorResponse, PriceComparisonResponse

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/marketplace",
    tags=["marketplace"],
    dependencies=[Depends(require_feature("page_inventory"))],
)
DbSession = Annotated[Session, Depends(get_db)]

ADDRESS_REQUIRED_ERROR = "Add your restaurant's address in Settings to see vendors near you."
STORAGE_ERROR = "Could not load the marketplace. Try again."


def _raise_http_error(exc: service.MarketplaceError) -> NoReturn:
    if isinstance(exc, service.AddressRequiredError):
        raise HTTPException(status.HTTP_409_CONFLICT, detail=ADDRESS_REQUIRED_ERROR) from exc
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
