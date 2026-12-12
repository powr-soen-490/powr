-- Source-File AI Declaration
-- AI contribution: 50% or more AI-generated
-- Issue #220: the powr team approves everyone who joins (U-S #17, issue #217).
--
-- Platform admins are powr team members. The flag is set by backend/scripts/set_platform_admin.py,
-- never through the app.
-- Safe to run again: everything is only added when missing.
-- Undo with: python -m app.core.database down (from backend/)

ALTER TABLE users ADD COLUMN IF NOT EXISTS is_platform_admin BOOLEAN NOT NULL DEFAULT FALSE;

-- An owner invite is sent before the owner has a restaurant: they add it after creating their
-- account. Only owner invites may have no restaurant.
ALTER TABLE invites ALTER COLUMN restaurant_id DROP NOT NULL;
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'invites_restaurant_unless_owner'
    ) THEN
        ALTER TABLE invites ADD CONSTRAINT invites_restaurant_unless_owner
            CHECK (restaurant_id IS NOT NULL OR role = 'owner');
    END IF;
END $$;
CREATE INDEX IF NOT EXISTS idx_invites_owner_email ON invites(email) WHERE restaurant_id IS NULL;

-- Someone who should join powr: an owner (invited by an admin, or asking on the landing page)
-- or a kitchen manager an owner invited to their restaurant. Nobody gets an invite link until
-- the request is approved; the link sent then is invite_id (resending replaces it).
CREATE TABLE IF NOT EXISTS access_requests (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    role VARCHAR(20) NOT NULL CHECK (role IN ('owner', 'kitchen_manager')),
    email VARCHAR(255) NOT NULL,
    -- The restaurant a kitchen manager joins; NULL for an owner, who adds theirs later.
    restaurant_id UUID REFERENCES restaurants(id) ON DELETE CASCADE,
    -- 'waitlist' is for owners whose POS powr doesn't support yet (issue #234).
    status VARCHAR(20) NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'approved', 'declined', 'waitlist')),
    -- Who asked: the owner inviting a kitchen manager, or the admin inviting an owner. NULL when
    -- the person asked themselves (the landing page form).
    requested_by UUID REFERENCES users(id) ON DELETE SET NULL,
    decided_by UUID REFERENCES users(id) ON DELETE SET NULL,
    decided_at TIMESTAMP WITH TIME ZONE,
    invite_id UUID REFERENCES invites(id) ON DELETE SET NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT access_requests_restaurant_for_kitchen_managers
        CHECK ((role = 'owner') = (restaurant_id IS NULL)),
    CONSTRAINT access_requests_decision
        CHECK ((status IN ('pending', 'waitlist')) = (decided_at IS NULL))
);

CREATE INDEX IF NOT EXISTS idx_access_requests_status ON access_requests(status, created_at);
CREATE INDEX IF NOT EXISTS idx_access_requests_restaurant ON access_requests(restaurant_id);
-- One open request per person and place: asking again while one waits is a no-op.
CREATE UNIQUE INDEX IF NOT EXISTS uq_access_requests_open
    ON access_requests(LOWER(email), COALESCE(restaurant_id, '00000000-0000-0000-0000-000000000000'))
    WHERE status IN ('pending', 'waitlist');
