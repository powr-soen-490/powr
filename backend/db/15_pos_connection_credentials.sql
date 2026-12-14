-- Source-File AI Declaration
-- AI contribution: 50% or more AI-generated
-- Issue #205: each restaurant's POS connection holds its own login. The client ID, the
-- encrypted client secret and access token, the token's expiry and needs_reconnect move from
-- pos_credentials (one login per provider, shared by every restaurant) into pos_connections,
-- which has at most one row per restaurant and provider (its UNIQUE (restaurant_id, provider)
-- is in 04_pos_connections.sql). Restaurants connected before this all used the shared login,
-- so each of their connections gets its own copy of it.
-- The secrets are copied as they are and stay encrypted: their encryption context names the
-- provider and field, not the table (see app/modules/pos/credential_service.py).
-- A connection with no login to copy can't reach the POS, so it is removed; the owner connects
-- again. Sales and import jobs don't reference connections, so they all stay.
-- Safe to run again: pos_credentials is only read while it still exists.
-- Undo with: python -m app.core.database down (from backend/)

ALTER TABLE pos_connections
    ADD COLUMN IF NOT EXISTS client_id       TEXT,
    ADD COLUMN IF NOT EXISTS client_secret   TEXT,  -- encrypted
    ADD COLUMN IF NOT EXISTS access_token    TEXT,  -- encrypted; only from powr's own login
    ADD COLUMN IF NOT EXISTS expires_at      TIMESTAMP WITH TIME ZONE,
    -- True only when the POS rejected the saved client ID or secret; reconnecting clears it.
    ADD COLUMN IF NOT EXISTS needs_reconnect BOOLEAN NOT NULL DEFAULT FALSE;

DO $$
BEGIN
    IF to_regclass('pos_credentials') IS NOT NULL THEN
        -- A database created before the column existed (issue #173) never had a rejected login.
        ALTER TABLE pos_credentials
            ADD COLUMN IF NOT EXISTS needs_reconnect BOOLEAN NOT NULL DEFAULT FALSE;
        UPDATE pos_connections c
        SET client_id = p.client_id,
            client_secret = p.client_secret,
            access_token = p.access_token,
            expires_at = p.expires_at,
            needs_reconnect = p.needs_reconnect
        FROM pos_credentials p
        WHERE p.pos_name = c.provider AND c.client_id IS NULL;
        DROP TABLE pos_credentials;
    END IF;
END $$;

DELETE FROM pos_connections WHERE client_id IS NULL OR client_secret IS NULL;

ALTER TABLE pos_connections
    ALTER COLUMN client_id SET NOT NULL,
    ALTER COLUMN client_secret SET NOT NULL;
