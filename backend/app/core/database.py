# Source-File AI Declaration
# AI contribution: 50% or more AI-generated
"""Database engine, request-scoped sessions, connectivity checks and schema scripts."""

import argparse
import logging
from collections.abc import Iterator
from pathlib import Path

from fastapi import Request
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

logger = logging.getLogger(__name__)

# Without a timeout, an unresponsive host blocks a request until the OS gives up (often over a
# minute). Five seconds still leaves room for a suspended free-tier database to wake up.
CONNECT_TIMEOUT_SECONDS = 5

# The schema scripts (01_init.sql, 02_auth_tables.sql, ...). migrate_up runs them in name
# order; the backend's start command (python -m app.core.database up) calls it every start.
DB_SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "db"

# Undo db/02_auth_tables.sql and db/06_pos_sales_import.sql. Kept here instead of in db/,
# because migrate_up runs every .sql file in that folder.
DROP_AUTH_TABLES = (
    "DROP TABLE IF EXISTS password_reset_limits, password_reset_tokens, failed_login_attempts, "
    "revoked_sessions, eula_acceptances, "
    "invites, restaurant_memberships, users"
)
DROP_SALES_IMPORT_TABLES = (
    "DROP TABLE IF EXISTS sync_jobs, sales_order_lines, sales_orders, menu_modifiers, menu_items"
)
# Undo db/07_recipes.sql's tables. Its new ingredients columns stay: that table comes from
# 01_init.sql, which down never undoes.
DROP_RECIPE_TABLES = (
    "DROP TABLE IF EXISTS recipe_modifier_lines, recipe_lines, recipe_versions, recipes"
)
# Undo db/13_user_profile.sql. Runs before DROP_AUTH_TABLES, so IF EXISTS keeps a second
# down from failing once those tables are gone.
UNDO_USER_PROFILE = (
    "ALTER TABLE IF EXISTS users DROP COLUMN IF EXISTS first_name,"
    " DROP COLUMN IF EXISTS last_name, DROP COLUMN IF EXISTS phone_number,"
    " DROP COLUMN IF EXISTS address",
    "ALTER TABLE IF EXISTS restaurant_memberships ALTER COLUMN role DROP DEFAULT",
)
# Undo db/14_restaurant_profile.sql. Dropping currency also drops ck_restaurants_currency.
UNDO_RESTAURANT_PROFILE = (
    "ALTER TABLE IF EXISTS restaurants DROP COLUMN IF EXISTS phone_number,"
    " DROP COLUMN IF EXISTS time_zone, DROP COLUMN IF EXISTS currency,"
    " DROP COLUMN IF EXISTS onboarding_completed_at, DROP COLUMN IF EXISTS archived_at"
)
# Undo db/15_pos_connection_credentials.sql: put the logins back in pos_credentials, then drop
# them from pos_connections. pos_credentials holds one login per provider, so when restaurants
# have different logins only the newest connection's is kept. Does nothing once undone.
UNDO_POS_CONNECTION_CREDENTIALS = """
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema()
          AND table_name = 'pos_connections'
          AND column_name = 'client_secret'
    ) THEN
        CREATE TABLE IF NOT EXISTS pos_credentials (
            id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            pos_name VARCHAR(50) NOT NULL UNIQUE,
            client_id TEXT NOT NULL,
            client_secret TEXT NOT NULL,
            access_token TEXT,
            expires_at TIMESTAMPTZ,
            needs_reconnect BOOLEAN NOT NULL DEFAULT FALSE
        );
        INSERT INTO pos_credentials
            (pos_name, client_id, client_secret, access_token, expires_at, needs_reconnect)
        SELECT DISTINCT ON (provider)
            provider, client_id, client_secret, access_token, expires_at, needs_reconnect
        FROM pos_connections
        ORDER BY provider, created_at DESC, id
        ON CONFLICT (pos_name) DO NOTHING;
        ALTER TABLE pos_connections
            DROP COLUMN client_id, DROP COLUMN client_secret, DROP COLUMN access_token,
            DROP COLUMN expires_at, DROP COLUMN needs_reconnect;
    END IF;
END $$
"""
# Undo db/16_forecasting.sql, db/19_forecast_schedules.sql and db/24_model_lifecycle.sql
# (whose status check goes with forecast_runs).
DROP_FORECAST_TABLES = (
    "DROP TABLE IF EXISTS live_forecast_runs, forecast_models, forecast_schedules, "
    "dish_forecasts, forecast_runs"
)
# Undo db/23_ingredient_usage.sql. Runs first: its tables point at forecast_runs and recipes'
# ingredients.
DROP_INGREDIENT_USAGE_TABLES = "DROP TABLE IF EXISTS ingredient_forecasts, ingredient_usage"
# Undo db/17_access_requests.sql, db/21_access_request_details.sql (whose columns go with the
# table) and db/22_access_request_limits.sql. Owner invites have no restaurant, so they are
# deleted before restaurant_id is required again. IF EXISTS keeps a second down from failing.
UNDO_ACCESS_REQUESTS = (
    "DROP TABLE IF EXISTS access_request_limits",
    "DROP TABLE IF EXISTS access_requests",
    "DROP INDEX IF EXISTS idx_invites_owner_email",
    """
DO $$
BEGIN
    IF to_regclass('invites') IS NOT NULL THEN
        DELETE FROM invites WHERE restaurant_id IS NULL;
        ALTER TABLE invites DROP CONSTRAINT IF EXISTS invites_restaurant_unless_owner;
        ALTER TABLE invites ALTER COLUMN restaurant_id SET NOT NULL;
    END IF;
END $$
""",
    "ALTER TABLE IF EXISTS users DROP COLUMN IF EXISTS is_platform_admin",
)
# Undo db/20_restaurant_onboarding_progress.sql.
UNDO_ONBOARDING_PROGRESS = (
    """
DO $$
BEGIN
    IF to_regclass('users') IS NOT NULL THEN
        DROP TRIGGER IF EXISTS onboarding_progress_owner_name ON users;
    END IF;
    IF to_regclass('restaurant_memberships') IS NOT NULL THEN
        DROP TRIGGER IF EXISTS onboarding_progress_membership ON restaurant_memberships;
    END IF;
    IF to_regclass('vendors') IS NOT NULL THEN
        DROP TRIGGER IF EXISTS onboarding_progress_vendor ON vendors;
    END IF;
    IF to_regclass('sales_orders') IS NOT NULL THEN
        DROP TRIGGER IF EXISTS onboarding_progress_sales_orders_insert ON sales_orders;
        DROP TRIGGER IF EXISTS onboarding_progress_sales_orders_update ON sales_orders;
        DROP TRIGGER IF EXISTS onboarding_progress_sales_orders_delete ON sales_orders;
    END IF;
    IF to_regclass('sales_order_lines') IS NOT NULL THEN
        DROP TRIGGER IF EXISTS onboarding_progress_sales_lines_insert ON sales_order_lines;
        DROP TRIGGER IF EXISTS onboarding_progress_sales_lines_update ON sales_order_lines;
        DROP TRIGGER IF EXISTS onboarding_progress_sales_lines_delete ON sales_order_lines;
    END IF;
    IF to_regclass('recipe_versions') IS NOT NULL THEN
        DROP TRIGGER IF EXISTS onboarding_progress_recipe_version ON recipe_versions;
    END IF;
    IF to_regclass('menu_items') IS NOT NULL THEN
        DROP TRIGGER IF EXISTS onboarding_progress_menu_item ON menu_items;
    END IF;
    IF to_regclass('pos_connections') IS NOT NULL THEN
        DROP TRIGGER IF EXISTS onboarding_progress_pos_connection ON pos_connections;
    END IF;
    IF to_regclass('restaurants') IS NOT NULL THEN
        DROP TRIGGER IF EXISTS onboarding_progress_restaurant ON restaurants;
    END IF;
END
$$
""",
    "DROP FUNCTION IF EXISTS refresh_onboarding_progress_from_owner()",
    "DROP FUNCTION IF EXISTS refresh_onboarding_progress_from_membership()",
    "DROP FUNCTION IF EXISTS refresh_onboarding_progress_from_restaurant()",
    "DROP FUNCTION IF EXISTS refresh_onboarding_progress_from_statement()",
    "DROP FUNCTION IF EXISTS refresh_onboarding_progress_from_row()",
    "DROP FUNCTION IF EXISTS refresh_restaurant_onboarding_progress(UUID, BOOLEAN)",
    "DROP TABLE IF EXISTS restaurant_onboarding_progress",
)


def create_session_factory(database_url: str) -> sessionmaker[Session]:
    # pool_pre_ping replaces connections dropped while the free-tier database was suspended.
    # hide_parameters keeps bound values (phone numbers, addresses, password hashes) out of
    # database error messages, which are logged with their tracebacks.
    engine = create_engine(
        database_url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        hide_parameters=True,
        connect_args={"connect_timeout": CONNECT_TIMEOUT_SECONDS},
    )
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db(request: Request) -> Iterator[Session]:
    session_factory: sessionmaker[Session] = request.app.state.session_factory
    with session_factory() as session:
        yield session


def is_database_reachable(session: Session) -> bool:
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.exception("Database connectivity check failed")
        return False
    return True


def migrate_up(engine: Engine) -> None:
    """Runs every script in db/ in name order, in one transaction.

    The scripts only create what is missing, so this is safe to repeat and keeps existing data.
    """
    connection = engine.raw_connection()
    try:
        cursor = connection.cursor()
        for script in sorted(DB_SCRIPTS_DIR.glob("*.sql")):
            # Sent through the driver as-is: SQLAlchemy would read the '%' in the scripts'
            # header comments as parameter placeholders.
            cursor.execute(script.read_text(encoding="utf-8"))
        connection.commit()
    finally:
        connection.close()


def migrate_down(engine: Engine) -> None:
    """Undoes db/02_auth_tables.sql, db/06_pos_sales_import.sql, db/07_recipes.sql,
    db/13_auth_security_state.sql, db/13_user_profile.sql, db/14_restaurant_profile.sql,
    db/15_pos_connection_credentials.sql, db/16_forecasting.sql, db/17_access_requests.sql,
    db/19_forecast_schedules.sql, db/20_restaurant_onboarding_progress.sql,
    db/21_access_request_details.sql, db/22_access_request_limits.sql,
    db/23_ingredient_usage.sql and db/24_model_lifecycle.sql: drops their tables and columns
    and everything in them, except the POS logins, which go back to pos_credentials."""
    with engine.begin() as connection:
        connection.execute(text(DROP_INGREDIENT_USAGE_TABLES))
        for statement in UNDO_ONBOARDING_PROGRESS:
            connection.execute(text(statement))
        for statement in UNDO_ACCESS_REQUESTS:
            connection.execute(text(statement))
        connection.execute(text(DROP_FORECAST_TABLES))
        connection.execute(text(UNDO_POS_CONNECTION_CREDENTIALS))
        connection.execute(text(UNDO_RESTAURANT_PROFILE))
        for statement in UNDO_USER_PROFILE:
            connection.execute(text(statement))
        connection.execute(text(DROP_RECIPE_TABLES))
        connection.execute(text(DROP_SALES_IMPORT_TABLES))
        connection.execute(text(DROP_AUTH_TABLES))


if __name__ == "__main__":
    # From backend/: python -m app.core.database up   (or down)
    from app.core.config import get_settings

    parser = argparse.ArgumentParser(description="Apply or undo the schema scripts in db/.")
    parser.add_argument("direction", choices=["up", "down"])
    direction = parser.parse_args().direction
    engine = create_engine(str(get_settings().database_url))
    try:
        if direction == "up":
            migrate_up(engine)
        else:
            migrate_down(engine)
    finally:
        engine.dispose()
    print(f"Database migrated {direction}.")
