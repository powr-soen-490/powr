# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Add to my vendors (issue #186): copy a marketplace vendor and the products the restaurant
chose into its own vendors.

This module checks the request; app/modules/vendors/copy_service.py saves the copy. Each
chosen product names the restaurant's ingredient it is for, or asks for a new one named like
the product. Both must measure the same way (mass, volume or count), so pack sizes keep
meaning the same thing.

All or nothing: new ingredients are added in the same transaction as the copy, so a failed add
leaves no ingredients behind, and trying again does not run into them. A new ingredient whose
name the restaurant already uses (any capitals) reuses that ingredient instead.
"""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.modules.marketplace import repository
from app.modules.marketplace.service import (
    MarketplaceError,
    MarketplaceStorageError,
    restaurant_area,
)
from app.modules.recipes import ingredient_service
from app.modules.restaurants import service as restaurants_service
from app.modules.vendors import copy_service

KIND_WORDS = {"mass": "weight", "volume": "volume", "count": "count"}


class MarketplaceVendorNotFoundError(MarketplaceError):
    """No such marketplace vendor, or it does not deliver to the restaurant."""


class InvalidAddError(MarketplaceError):
    """The chosen products cannot be added as asked. The message is written for the user."""


class AddConflictError(MarketplaceError):
    """Something the add needed was changed at the same moment (e.g. the same new ingredient
    was added twice at once). Trying again works. The message is written for the user."""


@dataclass(frozen=True)
class ProductChoice:
    marketplace_product_id: UUID
    # None: a new ingredient named like the product (its ingredient_name), measured the same way
    ingredient_id: UUID | None


def _check_choices(choices: list[ProductChoice]) -> None:
    if not choices:
        raise InvalidAddError("Choose at least one product.")
    products = [c.marketplace_product_id for c in choices]
    if len(set(products)) != len(products):
        raise InvalidAddError("Each product can be chosen only once.")
    _check_distinct([c.ingredient_id for c in choices if c.ingredient_id is not None])


def _check_distinct(ingredient_ids: list[UUID]) -> None:
    if len(set(ingredient_ids)) != len(ingredient_ids):
        raise InvalidAddError("Choose a different ingredient for each product.")


def _ingredient_for(
    db: Session, restaurant_id: UUID, product: dict[str, Any], ingredient_id: UUID | None
) -> ingredient_service.Ingredient:
    if ingredient_id is None:
        # Not committed here: saved with the copy, or rolled back with it
        return ingredient_service.find_or_add_ingredient(
            db, restaurant_id=restaurant_id, name=product["ingredient_name"], kind=product["kind"]
        )
    try:
        return ingredient_service.get_ingredient(
            db, restaurant_id=restaurant_id, ingredient_id=ingredient_id
        )
    except ingredient_service.IngredientNotFoundError as exc:
        raise InvalidAddError(
            f"Choose one of your ingredients for {product['product_name']}."
        ) from exc


def _copied_item(
    db: Session, restaurant_id: UUID, product: dict[str, Any], ingredient_id: UUID | None
) -> copy_service.CopiedItem:
    ingredient = _ingredient_for(db, restaurant_id, product, ingredient_id)
    if not ingredient.is_active:
        # Never link a product to an archived ingredient without the restaurant noticing
        raise InvalidAddError(
            f"Your ingredient {ingredient.name} is archived. Restore it first, or choose "
            "another ingredient."
        )
    if ingredient.kind != product["kind"]:
        raise InvalidAddError(
            f"{product['product_name']} is sold by {KIND_WORDS[product['kind']]}, but "
            f"{ingredient.name} is measured by {KIND_WORDS[ingredient.kind]}. "
            "Choose an ingredient measured the same way."
        )
    return copy_service.CopiedItem(
        marketplace_product_id=product["id"],
        ingredient_id=ingredient.id,
        ingredient_name=ingredient.name,
        pack_description=product["pack_description"],
        pack_size_base_unit=product["pack_size_base_unit"],
        price_per_pack=product["price_per_pack"],
    )


def _build_copy(
    db: Session,
    restaurant_id: UUID,
    marketplace_vendor_id: UUID,
    address: restaurants_service.Address,
    choices: list[ProductChoice],
) -> copy_service.MarketplaceCopy:
    vendor = repository.get_vendor_delivering_to(
        db, marketplace_vendor_id, country=address.country, postal_code=address.postal_code
    )
    if vendor is None:
        raise MarketplaceVendorNotFoundError
    sold = {p["id"]: p for p in repository.list_products_of(db, [marketplace_vendor_id])}
    if any(c.marketplace_product_id not in sold for c in choices):
        raise InvalidAddError(f"{vendor['name']} does not sell one of the chosen products.")
    items = tuple(
        _copied_item(db, restaurant_id, sold[c.marketplace_product_id], c.ingredient_id)
        for c in choices
    )
    # Two new ingredients with the same name are one ingredient
    _check_distinct([item.ingredient_id for item in items])
    return copy_service.MarketplaceCopy(
        marketplace_vendor_id=marketplace_vendor_id,
        name=vendor["name"],
        contact_email=vendor["contact_email"],
        contact_phone=vendor["contact_phone"],
        delivery_weekdays=tuple(vendor["delivery_weekdays"]),
        order_minimum_amount=vendor["order_minimum_amount"],
        items=items,
    )


def add_to_my_vendors(
    db: Session,
    restaurant_id: UUID,
    marketplace_vendor_id: UUID,
    choices: list[ProductChoice],
) -> copy_service.CopyResult:
    """Copies the vendor (or reuses the restaurant's copy of it) and the chosen products, and
    adds the new ingredients they need, all in one transaction."""
    _check_choices(choices)
    address = restaurant_area(db, restaurant_id)
    try:
        copy = _build_copy(db, restaurant_id, marketplace_vendor_id, address, choices)
    except MarketplaceError:
        db.rollback()  # drops any new ingredient added so far
        raise
    except IntegrityError as exc:
        # The same new ingredient was added at the same moment, by another tab or person
        db.rollback()
        raise AddConflictError("One of these ingredients was just added. Try again.") from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise MarketplaceStorageError from exc
    # Commits the new ingredients with the copy, or rolls both back
    return copy_service.copy_from_marketplace(db, restaurant_id, copy)


def matching_ingredients(
    db: Session, restaurant_id: UUID, marketplace_vendor_id: UUID
) -> list[ingredient_service.Ingredient]:
    """The restaurant's active ingredients named like one of the vendor's products, so the Add
    dialog can choose them in one request instead of one search per product."""
    try:
        names = {
            p["ingredient_name"] for p in repository.list_products_of(db, [marketplace_vendor_id])
        }
        return ingredient_service.find_by_names(
            db, restaurant_id=restaurant_id, names=sorted(names)
        )
    except SQLAlchemyError as exc:
        raise MarketplaceStorageError from exc
