# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Pydantic response models for the marketplace endpoints."""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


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
