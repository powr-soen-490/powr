-- Source-File AI Declaration
-- AI contribution: 50% or more AI-generated
-- Issue #234: how many landing-page access requests each client IP sent in the current window.
-- Kept in PostgreSQL rather than in memory, so the limit holds across every server process.
-- Safe to run again: everything is only added when missing.
-- Undo with: python -m app.core.database down (from backend/)

CREATE TABLE IF NOT EXISTS access_request_limits (
    key TEXT PRIMARY KEY,
    attempts INTEGER NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_access_request_limits_expiry ON access_request_limits (expires_at);
