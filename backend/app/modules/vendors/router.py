# Source-File AI Declaration
# AI contribution: 50% or more AI-generated

import logging
from decimal import Decimal
from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.auth import CurrentUserDep
from app.core.database import get_db
from app.core.feature_flags import require_feature
from app.modules.vendors import service
from app.modules.vendors.models import Vendor, VendorItem, VendorSource

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/vendors",
    tags=["vendors"],
    dependencies=[Depends(require_feature("page_inventory"))],
)
DbSession = Annotated[Session, Depends(get_db)]


class VendorCreatePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=255)
    contact_email: str | None = Field(default=None, max_length=255)
    contact_phone: str | None = Field(default=None, max_length=50)
    delivery_weekdays: list[int] = Field(min_length=1)
    order_cutoff_time: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    order_minimum_amount: Decimal | None = Field(
        default=None, ge=Decimal("0"), le=Decimal("99999999.99"), allow_inf_nan=False
    )
    source: VendorSource = "manual"


class VendorUpdatePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=255)
    contact_email: str | None = Field(default=None, max_length=255)
    contact_phone: str | None = Field(default=None, max_length=50)
    delivery_weekdays: list[int] = Field(min_length=1)
    order_cutoff_time: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    order_minimum_amount: Decimal | None = Field(
        default=None, ge=Decimal("0"), le=Decimal("99999999.99"), allow_inf_nan=False
    )


class VendorItemCreatePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ingredient_id: UUID
    pack_description: str = Field(min_length=1, max_length=255)
    pack_size_base_unit: Decimal = Field(
        gt=Decimal("0"), le=Decimal("9999999999.9999"), allow_inf_nan=False
    )
    price_per_pack: Decimal = Field(ge=Decimal("0"), le=Decimal("99999999.99"), allow_inf_nan=False)
    is_preferred: bool = False


class VendorItemUpdatePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pack_description: str = Field(min_length=1, max_length=255)
    pack_size_base_unit: Decimal = Field(
        gt=Decimal("0"), le=Decimal("9999999999.9999"), allow_inf_nan=False
    )
    price_per_pack: Decimal = Field(ge=Decimal("0"), le=Decimal("99999999.99"), allow_inf_nan=False)


class PreferredVendorPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vendor_item_id: UUID


class CsvImportPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    csv_content: str = Field(min_length=1, max_length=1_000_000)


class RejectedRowResponse(BaseModel):
    row_number: int
    reason: str
    raw_data: dict[str, str]


class CsvImportResponse(BaseModel):
    imported_count: int
    rejected_rows: list[RejectedRowResponse]


def _raise_http_error(exc: service.VendorError) -> NoReturn:
    if isinstance(exc, (service.VendorNotFoundError, service.VendorItemNotFoundError)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    if isinstance(exc, service.VendorValidationError):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    if isinstance(exc, service.VendorConflictError):
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    raise HTTPException(
        status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Database error processing vendor request."
    ) from exc


@router.get("", response_model=list[Vendor])
def list_vendors(user: CurrentUserDep, db: DbSession) -> list[Vendor]:
    return service.list_vendors(db, user.restaurant_id)


@router.post("", response_model=Vendor, status_code=status.HTTP_201_CREATED)
def create_vendor(payload: VendorCreatePayload, user: CurrentUserDep, db: DbSession) -> Vendor:
    try:
        vendor = service.create_vendor(
            db,
            restaurant_id=user.restaurant_id,
            name=payload.name,
            contact_email=payload.contact_email,
            contact_phone=payload.contact_phone,
            delivery_weekdays=payload.delivery_weekdays,
            order_cutoff_time=payload.order_cutoff_time,
            order_minimum_amount=payload.order_minimum_amount,
            source=payload.source,
        )
    except service.VendorError as exc:
        _raise_http_error(exc)
    logger.info("Vendor created (vendor_id=%s, restaurant_id=%s)", vendor.id, user.restaurant_id)
    return vendor


@router.get("/{vendor_id}", response_model=Vendor)
def get_vendor(vendor_id: UUID, user: CurrentUserDep, db: DbSession) -> Vendor:
    try:
        return service.get_vendor(db, user.restaurant_id, vendor_id)
    except service.VendorError as exc:
        _raise_http_error(exc)


@router.put("/{vendor_id}", response_model=Vendor)
def update_vendor(
    vendor_id: UUID, payload: VendorUpdatePayload, user: CurrentUserDep, db: DbSession
) -> Vendor:
    try:
        return service.update_vendor(
            db,
            restaurant_id=user.restaurant_id,
            vendor_id=vendor_id,
            name=payload.name,
            contact_email=payload.contact_email,
            contact_phone=payload.contact_phone,
            delivery_weekdays=payload.delivery_weekdays,
            order_cutoff_time=payload.order_cutoff_time,
            order_minimum_amount=payload.order_minimum_amount,
        )
    except service.VendorError as exc:
        _raise_http_error(exc)


@router.delete("/{vendor_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_vendor(vendor_id: UUID, user: CurrentUserDep, db: DbSession) -> None:
    try:
        service.delete_vendor(db, user.restaurant_id, vendor_id)
    except service.VendorError as exc:
        _raise_http_error(exc)


@router.get("/{vendor_id}/items", response_model=list[VendorItem])
def list_vendor_items(vendor_id: UUID, user: CurrentUserDep, db: DbSession) -> list[VendorItem]:
    return service.list_vendor_items(db, user.restaurant_id, vendor_id=vendor_id)


@router.post("/{vendor_id}/items", response_model=VendorItem, status_code=status.HTTP_201_CREATED)
def create_vendor_item(
    vendor_id: UUID, payload: VendorItemCreatePayload, user: CurrentUserDep, db: DbSession
) -> VendorItem:
    try:
        return service.create_vendor_item(
            db,
            restaurant_id=user.restaurant_id,
            vendor_id=vendor_id,
            ingredient_id=payload.ingredient_id,
            pack_description=payload.pack_description,
            pack_size_base_unit=payload.pack_size_base_unit,
            price_per_pack=payload.price_per_pack,
            is_preferred=payload.is_preferred,
        )
    except service.VendorError as exc:
        _raise_http_error(exc)


@router.put("/items/{item_id}", response_model=VendorItem)
def update_vendor_item(
    item_id: UUID, payload: VendorItemUpdatePayload, user: CurrentUserDep, db: DbSession
) -> VendorItem:
    try:
        return service.update_vendor_item(
            db,
            restaurant_id=user.restaurant_id,
            item_id=item_id,
            pack_description=payload.pack_description,
            pack_size_base_unit=payload.pack_size_base_unit,
            price_per_pack=payload.price_per_pack,
        )
    except service.VendorError as exc:
        _raise_http_error(exc)


@router.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_vendor_item(item_id: UUID, user: CurrentUserDep, db: DbSession) -> None:
    try:
        service.delete_vendor_item(db, user.restaurant_id, item_id)
    except service.VendorError as exc:
        _raise_http_error(exc)


@router.put("/ingredients/{ingredient_id}/preferred", status_code=status.HTTP_204_NO_CONTENT)
def set_preferred_vendor(
    ingredient_id: UUID, payload: PreferredVendorPayload, user: CurrentUserDep, db: DbSession
) -> None:
    try:
        service.set_preferred_vendor_item(
            db, user.restaurant_id, ingredient_id, payload.vendor_item_id
        )
    except service.VendorError as exc:
        _raise_http_error(exc)


@router.post("/{vendor_id}/items/import-csv", response_model=CsvImportResponse)
def import_vendor_items_csv(
    vendor_id: UUID,
    payload: CsvImportPayload,
    user: CurrentUserDep,
    db: DbSession,
) -> CsvImportResponse:
    try:
        result = service.import_vendor_items_csv(
            db, user.restaurant_id, vendor_id, payload.csv_content
        )
    except service.VendorError as exc:
        _raise_http_error(exc)

    logger.info(
        "CSV import endpoint finished (vendor_id=%s, restaurant_id=%s, imported=%d, rejected=%d)",
        vendor_id,
        user.restaurant_id,
        result.imported_count,
        len(result.rejected_rows),
    )
    return CsvImportResponse(
        imported_count=result.imported_count,
        rejected_rows=[
            RejectedRowResponse(row_number=r.row_number, reason=r.reason, raw_data=r.raw_data)
            for r in result.rejected_rows
        ],
    )
