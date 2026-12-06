-- Source-File AI Declaration
-- AI contribution: 50% or more AI-generated
-- Issue #205: the user's own details, and owner as the default membership role.
-- Every column stays empty for accounts created before sign-up asked for them.
-- Phone numbers and addresses are personal data: never log them or put them in error messages.
-- Safe to run again: columns are only added when they are missing.
-- Undo with: python -m app.core.database down (from backend/)

ALTER TABLE users
    ADD COLUMN IF NOT EXISTS first_name   VARCHAR(100),
    ADD COLUMN IF NOT EXISTS last_name    VARCHAR(100),
    ADD COLUMN IF NOT EXISTS phone_number VARCHAR(30),
    ADD COLUMN IF NOT EXISTS address      VARCHAR(255);

ALTER TABLE restaurant_memberships ALTER COLUMN role SET DEFAULT 'owner';
