# Source-File AI Declaration
# AI contribution: 50% or more AI-generated

from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.vendors.models import VendorSource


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
