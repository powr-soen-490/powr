# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Pydantic request and response models for the marketplace endpoints."""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.vendors.models import Vendor, VendorItem


class MarketplaceProductResponse(BaseModel):
    id: UUID
    ingredient_name: str
    product_name: str
    kind: str
    unit: str  # kg, L or each
    pack_description: str
    pack_size_base_unit: Decimal
    price_per_pack: Decimal
    price_per_unit: Decimal
    price_source: str
    price_updated_at: datetime
    is_stale: bool


class MarketplaceVendorResponse(BaseModel):
    id: UUID
    name: str
    description: str | None
    contact_email: str | None
    contact_phone: str | None
    city: str
    region: str
    # 0 = Monday ... 6 = Sunday
    delivery_weekdays: list[int]
    order_minimum_amount: Decimal | None
    # The restaurant's own copy, when it already added this vendor
    my_vendor_id: UUID | None
    products: list[MarketplaceProductResponse]


class VendorSummaryResponse(BaseModel):
    id: UUID
    name: str
    city: str
    delivery_weekdays: list[int]
    order_minimum_amount: Decimal | None
    my_vendor_id: UUID | None


class PriceComparisonResponse(BaseModel):
    # quote: a vendor's price that can be added; reference: a benchmark such as USDA's
    type: Literal["quote", "reference"]
    id: UUID
    ingredient_name: str
    product_name: str
    kind: str
    unit: str
    pack_description: str
    pack_size_base_unit: Decimal
    price_per_pack: Decimal
    price_per_pack_high: Decimal | None
    price_per_unit: Decimal
    price_per_unit_high: Decimal | None
    source: str
    price_updated_at: datetime
    is_stale: bool
    vendor: VendorSummaryResponse | None
    market_name: str | None


class ProductChoicePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    marketplace_product_id: UUID
    # The restaurant's ingredient this product is for. Left out (or null): a new ingredient
    # named like the product, added in the same transaction as the vendor.
    ingredient_id: UUID | None = None


class AddToMyVendorsPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    products: list[ProductChoicePayload] = Field(min_length=1, max_length=100)


class AddToMyVendorsResponse(BaseModel):
    vendor: Vendor
    # False when the products were added to the restaurant's existing copy
    created_vendor: bool
    added_items: list[VendorItem]
    # Chosen products that were already in the copy, so nothing was added for them
    already_added_product_ids: list[UUID]


class PriceChangeResponse(BaseModel):
    vendor_item_id: UUID
    vendor_id: UUID
    vendor_name: str
    product_name: str
    kind: str  # how the product is sold now: mass, volume or count
    # The restaurant's item; its pack size is in the base unit (g, ml or each)
    pack_description: str
    my_pack_size_base_unit: Decimal
    my_price_per_pack: Decimal
    # The marketplace now
    marketplace_pack_description: str
    marketplace_pack_size_base_unit: Decimal
    # The marketplace price when the item was copied or last reviewed
    previous_marketplace_price: Decimal | None
    marketplace_price_per_pack: Decimal
    price_source: str
    price_updated_at: datetime
    # False when the product is now sold another way than the ingredient is measured;
    # update_refused_reason then says why, for the user
    can_update: bool
    update_refused_reason: str | None


class ReviewPriceChangesPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vendor_item_ids: list[UUID] = Field(min_length=1, max_length=500)


class ReviewPriceChangesResponse(BaseModel):
    updated_count: int
