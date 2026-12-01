# Source-File AI Declaration
# AI contribution: 50% or more AI-generated

from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

VendorSource = Literal["manual", "marketplace"]


class Vendor(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: UUID
    restaurant_id: UUID
    name: str = Field(min_length=1, max_length=255)
    contact_email: str | None = Field(default=None, max_length=255)
    contact_phone: str | None = Field(default=None, max_length=50)
    # 0 = Monday … 6 = Sunday; at least one required (enforced by service)
    delivery_weekdays: tuple[int, ...] = ()
    order_cutoff_time: str | None = None  # "HH:MM"
    order_minimum_amount: Decimal | None = Field(default=None, ge=Decimal("0"), allow_inf_nan=False)
    source: VendorSource = "manual"
    # The marketplace vendor this one was copied from (issue #186), if any
    marketplace_vendor_id: UUID | None = None


class VendorItem(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: UUID
    restaurant_id: UUID
    vendor_id: UUID
    ingredient_id: UUID
    pack_description: str = Field(min_length=1, max_length=255)
    # quantity in the ingredient's base unit
    pack_size_base_unit: Decimal = Field(gt=Decimal("0"), allow_inf_nan=False)
    price_per_pack: Decimal = Field(ge=Decimal("0"), allow_inf_nan=False)
    is_preferred: bool = False
    # The marketplace product this item was copied from (issue #186), if any
    marketplace_product_id: UUID | None = None
