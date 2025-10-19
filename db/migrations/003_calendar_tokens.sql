-- Migration 003: Calendar OAuth2 Tokens
-- Providers: Google Calendar, Microsoft Outlook (epic-04, adr-005)
-- Security: AES-256 encrypted tokens, RLS per tenant

CREATE TABLE IF NOT EXISTS calendar_tokens (
    -- Composite Primary Key
    tenant_id UUID NOT NULL,
    provider VARCHAR(32) NOT NULL CHECK (provider IN ('google', 'microsoft')),

    -- OAuth2 Tokens (ENCRYPTED at application layer before INSERT)
    access_token_enc BYTEA NOT NULL, -- AES-256-GCM encrypted
    refresh_token_enc BYTEA NOT NULL, -- AES-256-GCM encrypted
    token_type VARCHAR(16) NOT NULL DEFAULT 'Bearer',

    -- Token Expiry
    expires_at TIMESTAMPTZ NOT NULL,
    scopes TEXT NOT NULL, -- Space-separated scope list (e.g., "calendar.events calendar.freebusy")

    -- Audit Trail
    authorized_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), -- Initial OAuth consent timestamp
    last_refreshed_at TIMESTAMPTZ, -- Last successful token refresh
    refresh_failures_count SMALLINT DEFAULT 0, -- Consecutive refresh failures (alert at 2)

    -- Metadata
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    -- Primary Key
    PRIMARY KEY (tenant_id, provider)
);

-- Indexes

-- Fast tenant + provider lookup (OAuth2 refresh jobs)
CREATE INDEX idx_calendar_tokens_tenant_provider ON calendar_tokens(tenant_id, provider);

-- Token expiry monitoring (auto-refresh job scans this)
CREATE INDEX idx_calendar_tokens_expires_at ON calendar_tokens(expires_at) WHERE expires_at < NOW() + INTERVAL '1 hour';

-- Refresh failure monitoring (alert on failures_count >= 2)
CREATE INDEX idx_calendar_tokens_failures ON calendar_tokens(refresh_failures_count) WHERE refresh_failures_count >= 2;

-- Comment
COMMENT ON TABLE calendar_tokens IS 'OAuth2 access/refresh tokens for Google Calendar & Microsoft Outlook (encrypted with AES-256)';
COMMENT ON COLUMN calendar_tokens.access_token_enc IS 'Encrypted access token (AES-256-GCM, decrypt at application layer)';
COMMENT ON COLUMN calendar_tokens.refresh_token_enc IS 'Encrypted refresh token (AES-256-GCM, never logged/exposed)';
COMMENT ON COLUMN calendar_tokens.expires_at IS 'Access token expiration timestamp (auto-refresh job monitors this)';
COMMENT ON COLUMN calendar_tokens.refresh_failures_count IS 'Consecutive refresh failures (PagerDuty alert at 2)';

-- Row-Level Security (RLS) for Multi-Tenant Isolation
ALTER TABLE calendar_tokens ENABLE ROW LEVEL SECURITY;

CREATE POLICY calendar_tokens_tenant_isolation_policy ON calendar_tokens
    FOR ALL
    USING (tenant_id = current_setting('app.current_tenant_id')::UUID);

-- Grant permissions
GRANT SELECT, INSERT, UPDATE ON calendar_tokens TO service_role; -- UPDATE for token refresh
GRANT SELECT ON calendar_tokens TO analytics_role; -- Read-only (tokens encrypted, safe for analytics)

-- Trigger: Update updated_at timestamp
CREATE OR REPLACE FUNCTION update_calendar_tokens_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER calendar_tokens_updated_at_trigger
    BEFORE UPDATE ON calendar_tokens
    FOR EACH ROW
    EXECUTE FUNCTION update_calendar_tokens_updated_at();

-- Trigger: Reset refresh_failures_count on successful refresh
CREATE OR REPLACE FUNCTION reset_calendar_token_failures()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.last_refreshed_at > OLD.last_refreshed_at THEN
        NEW.refresh_failures_count = 0;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER calendar_tokens_reset_failures_trigger
    BEFORE UPDATE ON calendar_tokens
    FOR EACH ROW
    WHEN (NEW.last_refreshed_at > OLD.last_refreshed_at)
    EXECUTE FUNCTION reset_calendar_token_failures();
