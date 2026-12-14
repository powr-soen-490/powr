-- Source-File AI Declaration
-- AI contribution: 50% or more AI-generated
-- Persistent login failures and revoked sessions.

CREATE TABLE IF NOT EXISTS failed_login_attempts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    client_ip TEXT NOT NULL,
    email VARCHAR(255) NOT NULL,
    occurred_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_failed_login_attempts_lookup
    ON failed_login_attempts (client_ip, email, occurred_at);
CREATE INDEX IF NOT EXISTS idx_failed_login_attempts_expiry
    ON failed_login_attempts (occurred_at);

CREATE TABLE IF NOT EXISTS revoked_sessions (
    token_hash CHAR(64) PRIMARY KEY,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_revoked_sessions_expiry
    ON revoked_sessions (expires_at);
