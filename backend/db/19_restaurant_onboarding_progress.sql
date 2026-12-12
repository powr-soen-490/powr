-- Source-File AI Declaration
-- AI contribution: 50% or more AI-generated
-- Tracks the current onboarding step and when the restaurant entered it. Existing restaurants
-- start with an estimated tracking baseline because prior step-transition times were not stored.

CREATE TABLE IF NOT EXISTS restaurant_onboarding_progress (
    restaurant_id UUID PRIMARY KEY REFERENCES restaurants(id) ON DELETE CASCADE,
    current_step VARCHAR(20) NOT NULL
        CHECK (current_step IN ('toast', 'address', 'menu', 'vendors', 'name', 'complete')),
    step_started_at TIMESTAMP WITH TIME ZONE NOT NULL,
    duration_is_estimated BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE OR REPLACE FUNCTION refresh_restaurant_onboarding_progress(
    target_restaurant_id UUID,
    is_estimated BOOLEAN DEFAULT FALSE
) RETURNS VOID
LANGUAGE plpgsql
AS $$
DECLARE
    next_step VARCHAR(20);
BEGIN
    SELECT CASE
        WHEN NOT EXISTS (
            SELECT 1 FROM pos_connections pc
            WHERE pc.restaurant_id = r.id AND pc.provider = 'TOAST'
        ) THEN 'toast'
        WHEN r.country IS NULL THEN 'address'
        WHEN NOT EXISTS (
            SELECT 1
            FROM menu_items mi
            WHERE mi.restaurant_id = r.id AND NOT mi.is_mock
              AND (
                  mi.is_active
                  OR EXISTS (
                      SELECT 1 FROM recipes recipe
                      JOIN recipe_versions version
                        ON version.recipe_id = recipe.id
                       AND version.restaurant_id = recipe.restaurant_id
                      WHERE recipe.restaurant_id = r.id AND recipe.menu_item_id = mi.id
                        AND version.effective_from <= CURRENT_TIMESTAMP
                  )
                  OR EXISTS (
                      SELECT 1
                      FROM sales_order_lines line
                      JOIN sales_orders order_row
                        ON order_row.id = line.sales_order_id
                       AND order_row.restaurant_id = line.restaurant_id
                      WHERE line.restaurant_id = r.id AND order_row.provider = mi.provider
                        AND line.pos_item_id = mi.pos_item_id
                        AND line.business_date >= CURRENT_DATE - 90
                        AND NOT line.is_voided AND NOT order_row.is_mock
                  )
              )
        ) OR EXISTS (
            SELECT 1
            FROM menu_items mi
            WHERE mi.restaurant_id = r.id AND NOT mi.is_mock
              AND (
                  mi.is_active
                  OR EXISTS (
                      SELECT 1
                      FROM sales_order_lines line
                      JOIN sales_orders order_row
                        ON order_row.id = line.sales_order_id
                       AND order_row.restaurant_id = line.restaurant_id
                      WHERE line.restaurant_id = r.id AND order_row.provider = mi.provider
                        AND line.pos_item_id = mi.pos_item_id
                        AND line.business_date >= CURRENT_DATE - 90
                        AND NOT line.is_voided AND NOT order_row.is_mock
                  )
              )
              AND NOT EXISTS (
                  SELECT 1
                  FROM recipes recipe
                  JOIN recipe_versions version
                    ON version.recipe_id = recipe.id
                   AND version.restaurant_id = recipe.restaurant_id
                  WHERE recipe.restaurant_id = r.id AND recipe.menu_item_id = mi.id
                    AND version.effective_from <= CURRENT_TIMESTAMP
              )
        ) THEN 'menu'
        WHEN NOT EXISTS (
            SELECT 1 FROM vendors v WHERE v.restaurant_id = r.id
        ) THEN 'vendors'
        WHEN NOT EXISTS (
            SELECT 1
            FROM restaurant_memberships rm
            JOIN users u ON u.id = rm.user_id
            WHERE rm.restaurant_id = r.id AND rm.role = 'owner'
              AND NULLIF(BTRIM(u.first_name), '') IS NOT NULL
        ) THEN 'name'
        ELSE 'complete'
    END
    INTO next_step
    FROM restaurants r
    WHERE r.id = target_restaurant_id;

    IF next_step IS NULL THEN
        RETURN;
    END IF;

    INSERT INTO restaurant_onboarding_progress (
        restaurant_id, current_step, step_started_at, duration_is_estimated
    )
    VALUES (target_restaurant_id, next_step, clock_timestamp(), is_estimated)
    ON CONFLICT (restaurant_id) DO UPDATE
    SET current_step = EXCLUDED.current_step,
        step_started_at = CASE
            WHEN restaurant_onboarding_progress.current_step IS DISTINCT FROM EXCLUDED.current_step
                THEN clock_timestamp()
            ELSE restaurant_onboarding_progress.step_started_at
        END,
        duration_is_estimated = CASE
            WHEN restaurant_onboarding_progress.current_step IS DISTINCT FROM EXCLUDED.current_step
                THEN is_estimated
            ELSE restaurant_onboarding_progress.duration_is_estimated
        END;
END;
$$;

CREATE OR REPLACE FUNCTION refresh_onboarding_progress_from_row()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        PERFORM refresh_restaurant_onboarding_progress(OLD.restaurant_id);
        RETURN OLD;
    END IF;
    PERFORM refresh_restaurant_onboarding_progress(NEW.restaurant_id);
    IF TG_OP = 'UPDATE' AND OLD.restaurant_id IS DISTINCT FROM NEW.restaurant_id THEN
        PERFORM refresh_restaurant_onboarding_progress(OLD.restaurant_id);
    END IF;
    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION refresh_onboarding_progress_from_owner()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    affected_user_id UUID;
BEGIN
    affected_user_id := CASE WHEN TG_OP = 'DELETE' THEN OLD.user_id ELSE NEW.user_id END;
    PERFORM refresh_restaurant_onboarding_progress(rm.restaurant_id)
    FROM restaurant_memberships rm
    WHERE rm.user_id = affected_user_id AND rm.role = 'owner';
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION refresh_onboarding_progress_from_membership()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        PERFORM refresh_restaurant_onboarding_progress(OLD.restaurant_id);
        RETURN OLD;
    END IF;
    PERFORM refresh_restaurant_onboarding_progress(NEW.restaurant_id);
    IF TG_OP = 'UPDATE' AND OLD.restaurant_id IS DISTINCT FROM NEW.restaurant_id THEN
        PERFORM refresh_restaurant_onboarding_progress(OLD.restaurant_id);
    END IF;
    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION refresh_onboarding_progress_from_restaurant()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    PERFORM refresh_restaurant_onboarding_progress(NEW.id);
    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION refresh_onboarding_progress_from_statement()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    affected_restaurant_id UUID;
    changed_restaurants_query TEXT;
BEGIN
    IF TG_OP = 'INSERT' THEN
        changed_restaurants_query := 'SELECT DISTINCT restaurant_id FROM new_rows';
    ELSIF TG_OP = 'DELETE' THEN
        changed_restaurants_query := 'SELECT DISTINCT restaurant_id FROM old_rows';
    ELSE
        changed_restaurants_query :=
            'SELECT restaurant_id FROM new_rows UNION SELECT restaurant_id FROM old_rows';
    END IF;

    FOR affected_restaurant_id IN EXECUTE changed_restaurants_query LOOP
        PERFORM refresh_restaurant_onboarding_progress(affected_restaurant_id);
    END LOOP;
    RETURN NULL;
END;
$$;

DROP TRIGGER IF EXISTS onboarding_progress_restaurant ON restaurants;
CREATE TRIGGER onboarding_progress_restaurant
AFTER INSERT OR UPDATE ON restaurants
FOR EACH ROW EXECUTE FUNCTION refresh_onboarding_progress_from_restaurant();

DROP TRIGGER IF EXISTS onboarding_progress_pos_connection ON pos_connections;
CREATE TRIGGER onboarding_progress_pos_connection
AFTER INSERT OR UPDATE OR DELETE ON pos_connections
FOR EACH ROW EXECUTE FUNCTION refresh_onboarding_progress_from_row();

DROP TRIGGER IF EXISTS onboarding_progress_menu_item ON menu_items;
CREATE TRIGGER onboarding_progress_menu_item
AFTER INSERT OR UPDATE OR DELETE ON menu_items
FOR EACH ROW EXECUTE FUNCTION refresh_onboarding_progress_from_row();

DROP TRIGGER IF EXISTS onboarding_progress_recipe_version ON recipe_versions;
CREATE TRIGGER onboarding_progress_recipe_version
AFTER INSERT OR UPDATE OR DELETE ON recipe_versions
FOR EACH ROW EXECUTE FUNCTION refresh_onboarding_progress_from_row();

DROP TRIGGER IF EXISTS onboarding_progress_vendor ON vendors;
CREATE TRIGGER onboarding_progress_vendor
AFTER INSERT OR DELETE ON vendors
FOR EACH ROW EXECUTE FUNCTION refresh_onboarding_progress_from_row();

DROP TRIGGER IF EXISTS onboarding_progress_sales_orders_insert ON sales_orders;
CREATE TRIGGER onboarding_progress_sales_orders_insert
AFTER INSERT ON sales_orders
REFERENCING NEW TABLE AS new_rows
FOR EACH STATEMENT EXECUTE FUNCTION refresh_onboarding_progress_from_statement();

DROP TRIGGER IF EXISTS onboarding_progress_sales_orders_update ON sales_orders;
CREATE TRIGGER onboarding_progress_sales_orders_update
AFTER UPDATE ON sales_orders
REFERENCING OLD TABLE AS old_rows NEW TABLE AS new_rows
FOR EACH STATEMENT EXECUTE FUNCTION refresh_onboarding_progress_from_statement();

DROP TRIGGER IF EXISTS onboarding_progress_sales_orders_delete ON sales_orders;
CREATE TRIGGER onboarding_progress_sales_orders_delete
AFTER DELETE ON sales_orders
REFERENCING OLD TABLE AS old_rows
FOR EACH STATEMENT EXECUTE FUNCTION refresh_onboarding_progress_from_statement();

DROP TRIGGER IF EXISTS onboarding_progress_sales_lines_insert ON sales_order_lines;
CREATE TRIGGER onboarding_progress_sales_lines_insert
AFTER INSERT ON sales_order_lines
REFERENCING NEW TABLE AS new_rows
FOR EACH STATEMENT EXECUTE FUNCTION refresh_onboarding_progress_from_statement();

DROP TRIGGER IF EXISTS onboarding_progress_sales_lines_update ON sales_order_lines;
CREATE TRIGGER onboarding_progress_sales_lines_update
AFTER UPDATE ON sales_order_lines
REFERENCING OLD TABLE AS old_rows NEW TABLE AS new_rows
FOR EACH STATEMENT EXECUTE FUNCTION refresh_onboarding_progress_from_statement();

DROP TRIGGER IF EXISTS onboarding_progress_sales_lines_delete ON sales_order_lines;
CREATE TRIGGER onboarding_progress_sales_lines_delete
AFTER DELETE ON sales_order_lines
REFERENCING OLD TABLE AS old_rows
FOR EACH STATEMENT EXECUTE FUNCTION refresh_onboarding_progress_from_statement();

DROP TRIGGER IF EXISTS onboarding_progress_membership ON restaurant_memberships;
CREATE TRIGGER onboarding_progress_membership
AFTER INSERT OR UPDATE OR DELETE ON restaurant_memberships
FOR EACH ROW EXECUTE FUNCTION refresh_onboarding_progress_from_membership();

DROP TRIGGER IF EXISTS onboarding_progress_owner_name ON users;
CREATE TRIGGER onboarding_progress_owner_name
AFTER UPDATE OF first_name ON users
FOR EACH ROW
WHEN (OLD.first_name IS DISTINCT FROM NEW.first_name)
EXECUTE FUNCTION refresh_onboarding_progress_from_owner();

DO $$
DECLARE
    restaurant RECORD;
BEGIN
    FOR restaurant IN SELECT id FROM restaurants LOOP
        PERFORM refresh_restaurant_onboarding_progress(restaurant.id, TRUE);
    END LOOP;
END;
$$;
