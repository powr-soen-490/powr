# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Builds a small kitchen for the ingredient usage tests: dishes, ingredients, recipe versions
and sales. Nothing here commits; each test runs in its own throwaway database."""

import json
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from tests.integration.helpers import TOAST


@dataclass(frozen=True)
class Sold:
    """A modifier chosen on a sold dish, as the import saves it."""

    pos_modifier_id: str
    quantity: str = "1"  # for the whole line, as Toast sends it: 2 plates with feta = 2


@dataclass(frozen=True)
class ModifierLine:
    """What a modifier does to one plate of a recipe version."""

    modifier_id: UUID
    ingredient_id: UUID
    effect: str  # add or remove
    quantity: str


class Kitchen:
    def __init__(self, db: Session, restaurant_id: UUID) -> None:
        self.db = db
        self.restaurant_id = restaurant_id

    def dish(self, pos_item_id: str) -> UUID:
        dish_id: UUID = self.db.execute(
            text(
                "INSERT INTO menu_items (restaurant_id, provider, pos_item_id, name, currency) "
                "VALUES (:restaurant_id, :provider, :pos_item_id, :pos_item_id, 'USD') "
                "RETURNING id"
            ),
            {"restaurant_id": self.restaurant_id, "provider": TOAST, "pos_item_id": pos_item_id},
        ).scalar_one()
        return dish_id

    def ingredient(self, name: str, kind: str = "mass", base_unit: str = "g") -> UUID:
        ingredient_id: UUID = self.db.execute(
            text(
                "INSERT INTO ingredients (restaurant_id, name, kind, base_unit) "
                "VALUES (:restaurant_id, :name, :kind, :base_unit) RETURNING id"
            ),
            {
                "restaurant_id": self.restaurant_id,
                "name": name,
                "kind": kind,
                "base_unit": base_unit,
            },
        ).scalar_one()
        return ingredient_id

    def modifier(self, pos_modifier_id: str) -> UUID:
        modifier_id: UUID = self.db.execute(
            text(
                "INSERT INTO menu_modifiers (restaurant_id, provider, pos_modifier_id, name, "
                "group_name) VALUES (:restaurant_id, :provider, :pos_modifier_id, "
                ":pos_modifier_id, 'Options') RETURNING id"
            ),
            {
                "restaurant_id": self.restaurant_id,
                "provider": TOAST,
                "pos_modifier_id": pos_modifier_id,
            },
        ).scalar_one()
        return modifier_id

    def version(
        self,
        dish_id: UUID,
        effective_from: datetime,
        lines: dict[UUID, str],
        modifier_lines: tuple[ModifierLine, ...] = (),
    ) -> UUID:
        """Add a recipe version of the dish: ingredient -> quantity in its base unit, plus what
        each modifier adds or removes."""
        recipe_id = self.db.execute(
            text(
                "INSERT INTO recipes (restaurant_id, menu_item_id) VALUES (:restaurant_id, :dish) "
                "ON CONFLICT (restaurant_id, menu_item_id) DO UPDATE SET menu_item_id = :dish "
                "RETURNING id"
            ),
            {"restaurant_id": self.restaurant_id, "dish": dish_id},
        ).scalar_one()
        version_id: UUID = self.db.execute(
            text(
                "INSERT INTO recipe_versions (restaurant_id, recipe_id, effective_from, "
                "menu_item_name) VALUES (:restaurant_id, :recipe_id, :effective_from, 'Dish') "
                "RETURNING id"
            ),
            {
                "restaurant_id": self.restaurant_id,
                "recipe_id": recipe_id,
                "effective_from": effective_from,
            },
        ).scalar_one()
        for ingredient_id, quantity in lines.items():
            self.db.execute(
                text(
                    "INSERT INTO recipe_lines (restaurant_id, recipe_version_id, ingredient_id, "
                    "quantity, entered_quantity, entered_unit) VALUES (:restaurant_id, "
                    ":version_id, :ingredient_id, :quantity, :quantity, 'g')"
                ),
                {
                    "restaurant_id": self.restaurant_id,
                    "version_id": version_id,
                    "ingredient_id": ingredient_id,
                    "quantity": Decimal(quantity),
                },
            )
        for line in modifier_lines:
            self.db.execute(
                text(
                    "INSERT INTO recipe_modifier_lines (restaurant_id, recipe_version_id, "
                    "menu_modifier_id, ingredient_id, effect, quantity, entered_quantity, "
                    "entered_unit) VALUES (:restaurant_id, :version_id, :modifier_id, "
                    ":ingredient_id, :effect, :quantity, :quantity, 'g')"
                ),
                {
                    "restaurant_id": self.restaurant_id,
                    "version_id": version_id,
                    "modifier_id": line.modifier_id,
                    "ingredient_id": line.ingredient_id,
                    "effect": line.effect,
                    "quantity": Decimal(line.quantity),
                },
            )
        return version_id

    def sell(
        self,
        pos_item_id: str,
        opened_at: datetime,
        quantity: str = "1",
        *,
        business_date: date | None = None,
        modifiers: tuple[Sold, ...] = (),
        voided: bool = False,
        mock: bool = False,
        price: str | None = None,
    ) -> None:
        """One order with one line. The business day defaults to the day the order opened;
        price is the line total."""
        order_id = uuid4()
        day = business_date or opened_at.date()
        self.db.execute(
            text(
                "INSERT INTO sales_orders (id, restaurant_id, provider, pos_order_id, "
                "business_date, opened_at, is_mock) VALUES (:id, :restaurant_id, :provider, "
                ":pos_order_id, :day, :opened_at, :mock)"
            ),
            {
                "id": order_id,
                "restaurant_id": self.restaurant_id,
                "provider": TOAST,
                "pos_order_id": str(order_id),
                "day": day,
                "opened_at": opened_at,
                "mock": mock,
            },
        )
        chosen = [
            {"pos_item_id": m.pos_modifier_id, "name": m.pos_modifier_id, "quantity": m.quantity}
            for m in modifiers
        ]
        self.db.execute(
            text(
                "INSERT INTO sales_order_lines (restaurant_id, sales_order_id, pos_line_id, "
                "pos_item_id, item_name, quantity, price, business_date, modifiers, is_voided) "
                "VALUES (:restaurant_id, :order_id, :line_id, :pos_item_id, :pos_item_id, "
                ":quantity, :price, :day, CAST(:modifiers AS jsonb), :voided)"
            ),
            {
                "restaurant_id": self.restaurant_id,
                "order_id": order_id,
                "line_id": str(uuid4()),
                "pos_item_id": pos_item_id,
                "quantity": Decimal(quantity),
                "day": day,
                "modifiers": json.dumps(chosen),
                "voided": voided,
                "price": None if price is None else Decimal(price),
            },
        )

    def usage(self) -> dict[tuple[date, UUID, UUID], Decimal]:
        """Saved usage: (day, dish, ingredient) -> quantity."""
        rows = self.db.execute(
            text(
                "SELECT business_date, menu_item_id, ingredient_id, quantity "
                "FROM ingredient_usage WHERE restaurant_id = :restaurant_id"
            ),
            {"restaurant_id": self.restaurant_id},
        )
        return {(r.business_date, r.menu_item_id, r.ingredient_id): r.quantity for r in rows}

    def forecast_run(self, training_end: date) -> UUID:
        """A finished forecast run whose forecasts start the day after training_end."""
        run_id: UUID = self.db.execute(
            text(
                "INSERT INTO forecast_runs (restaurant_id, provider, status, model_version, "
                "hyperparameters, training_start, training_end, finished_at) VALUES "
                "(:restaurant_id, :provider, 'done', 'xgb-quantile-1', '{}', :start, :end, now()) "
                "RETURNING id"
            ),
            {
                "restaurant_id": self.restaurant_id,
                "provider": TOAST,
                "start": date(2024, 1, 1),
                "end": training_end,
            },
        ).scalar_one()
        return run_id

    def dish_forecast(
        self, run_id: UUID, pos_item_id: str, day: date, quantiles: tuple[str, str, str]
    ) -> None:
        p10, p50, p90 = (Decimal(value) for value in quantiles)
        self.db.execute(
            text(
                "INSERT INTO dish_forecasts (restaurant_id, forecast_run_id, pos_item_id, "
                "item_name, business_date, p10, p50, p90) VALUES (:restaurant_id, :run_id, "
                ":pos_item_id, :pos_item_id, :day, :p10, :p50, :p90)"
            ),
            {
                "restaurant_id": self.restaurant_id,
                "run_id": run_id,
                "pos_item_id": pos_item_id,
                "day": day,
                "p10": p10,
                "p50": p50,
                "p90": p90,
            },
        )

    def ingredient_forecast(self, run_id: UUID) -> dict[tuple[date, UUID], tuple[str, ...]]:
        """Saved ingredient forecast: (day, ingredient) -> (P10, P50, P90), without trailing
        zeros so tests can compare them as written."""
        rows = self.db.execute(
            text(
                "SELECT business_date, ingredient_id, p10, p50, p90 FROM ingredient_forecasts "
                "WHERE restaurant_id = :restaurant_id AND forecast_run_id = :run_id"
            ),
            {"restaurant_id": self.restaurant_id, "run_id": run_id},
        )
        return {
            (r.business_date, r.ingredient_id): tuple(
                f"{value.normalize():f}" for value in (r.p10, r.p50, r.p90)
            )
            for r in rows
        }
