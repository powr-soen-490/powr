# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Toast endpoints: imported sales by day, and the live Toast menu."""

import logging
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.auth import OwnerDep
from app.core.database import get_db
from app.integrations.pos.models import MenuItem as PosMenuItem
from app.integrations.pos.models import MenuModifierGroup as PosModifierGroup
from app.integrations.pos.toast.adapter import ToastAdapter
from app.integrations.pos.toast.client import (
    ToastApiError,
    ToastAuthenticationError,
    ToastRateLimitError,
)
from app.modules.pos import credential_service, sales_service, toast_tokens
from app.schemas.pos import (
    DailySalesStats,
    MenuItemResponse,
    MenuModifierGroupResponse,
    MenuModifierOptionResponse,
    MenuResponse,
    SalesSummaryResponse,
)

router = APIRouter(prefix="/api/pos/toast", tags=["toast"])
LOGIN_REJECTED = "Toast rejected the saved login. Reconnect Toast."
DbSession = Annotated[Session, Depends(get_db)]
logger = logging.getLogger(__name__)


def _get_toast_adapter(db: Session, restaurant_id: UUID) -> ToastAdapter:
    """A ToastAdapter for the restaurant's own Toast connection that reuses its saved token,
    or HTTPException if it is not connected."""
    try:
        return toast_tokens.connected_toast_adapter(db, restaurant_id, currency="USD")
    except credential_service.ConnectionStorageError as exc:
        # The service logged a summary of the cause; the cause itself can quote saved secrets.
        logger.warning("Failed to retrieve the Toast connection for restaurant %s", restaurant_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve Toast connection.",
        ) from exc
    except toast_tokens.ToastNotConnectedError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Toast connection not configured for this restaurant.",
        ) from exc
    except toast_tokens.ToastLoginRejectedError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=LOGIN_REJECTED) from exc


@router.get("/sales-summary", response_model=SalesSummaryResponse)
def get_sales_summary(
    user: OwnerDep,
    db: DbSession,
    days: int = Query(30, ge=1, le=365, description="Number of days to pull"),
) -> SalesSummaryResponse:
    """Imported sales for the past N days, by business day.

    Only owners may call this endpoint. Reads the sales that Toast imports have saved, so it
    never calls Toast; days before the first import simply have no sales.
    """
    end_date = datetime.now(UTC).date()
    start_date = end_date - timedelta(days=days)
    try:
        summary = sales_service.get_sales_summary(
            db, restaurant_id=user.restaurant_id, start_date=start_date, end_date=end_date
        )
    except SQLAlchemyError as exc:
        logger.exception("Failed to read imported sales for restaurant %s", user.restaurant_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to read imported sales.",
        ) from exc
    return SalesSummaryResponse(
        days=days,
        start_date=start_date.isoformat(),
        end_date=end_date.isoformat(),
        total_orders=summary.total_orders,
        total_items=summary.total_items,
        total_revenue=summary.total_revenue,
        daily_stats=[
            DailySalesStats(
                date=day.business_date.isoformat(),
                orders=day.orders,
                items=day.items,
                revenue=day.revenue,
            )
            for day in summary.daily
        ],
    )


def _modifier_group_response(group: PosModifierGroup) -> MenuModifierGroupResponse:
    return MenuModifierGroupResponse(
        group_id=group.group_id,
        group_name=group.group_name,
        min_selections=group.min_selections,
        max_selections=group.max_selections,
        options=[
            MenuModifierOptionResponse(
                option_id=option.option_id,
                option_name=option.option_name,
                price=option.price,
            )
            for option in group.options
        ],
    )


def _menu_item_response(item: PosMenuItem) -> MenuItemResponse:
    return MenuItemResponse(
        item_id=item.item_id,
        item_name=item.item_name,
        price=item.price,
        currency=item.currency,
        modifier_groups=[_modifier_group_response(group) for group in item.modifier_groups],
    )


def _menu_response(menu_items: list[PosMenuItem]) -> MenuResponse:
    # The last item's currency, or USD until currency is stored on the POS connection.
    currency = menu_items[-1].currency if menu_items else "USD"
    return MenuResponse(currency=currency, items=[_menu_item_response(item) for item in menu_items])


def _toast_error_response(exc: ToastApiError, restaurant_id: UUID) -> HTTPException:
    """Log a failed Toast call and return the HTTPException to raise for it.

    Call it from the ``except`` block, so the traceback of an unexpected API error is logged.
    """
    if isinstance(exc, ToastAuthenticationError):
        logger.warning("Toast authentication failed for restaurant %s", restaurant_id)
        return HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=LOGIN_REJECTED)
    if isinstance(exc, ToastRateLimitError):
        logger.warning("Toast is limiting requests for restaurant %s", restaurant_id)
        return HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Toast is limiting requests right now. Try again in a few minutes.",
        )
    logger.exception("Toast API error for restaurant %s", restaurant_id)
    return HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail="Toast API error. Please try again later.",
    )


@router.get("/menu", response_model=MenuResponse)
def get_menu(
    user: OwnerDep,
    db: DbSession,
) -> MenuResponse:
    """Fetch the restaurant's menu items from Toast.

    Only owners may call this endpoint. Returns all menu items with prices and modifiers.
    Reuses the saved Toast token, so it only logs in when that token has expired.
    """
    adapter = _get_toast_adapter(db, user.restaurant_id)
    try:
        menu_items = adapter.fetch_menu_items()
    except ToastApiError as exc:
        raise _toast_error_response(exc, user.restaurant_id) from exc
    finally:
        adapter.close()
    return _menu_response(menu_items)
