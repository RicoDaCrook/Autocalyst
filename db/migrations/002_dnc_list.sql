-- Migration 002: DNC List (Do Not Call Registry)
-- Compliance: CR-002 (100% coverage), CR-009 (irreversible opt-out)
-- Referenced in: epic-05-compliance-dnc-disclosure.md

CREATE TABLE IF NOT EXISTS dnc_list (
    -- Composite Primary Key
    tenant_id UUID NOT NULL,
    phone_number VARCHAR(16) NOT NULL CHECK (phone_number ~ '^\+[1-9]\d{1,14}$'), -- E.164 format

    -- Opt-Out Metadata
    opted_out_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    opt_out_source VARCHAR(32) NOT NULL CHECK (opt_out_source IN ('call', 'manual')),
    opt_out_call_id UUID, -- Reference to events.event_id where opt-out was detected (NULL for manual)

    -- Audit Trail
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    -- Primary Key
    PRIMARY KEY (tenant_id, phone_number)
);

-- Indexes

-- Fast DNC check (pre-dial lookup)
CREATE INDEX idx_dnc_phone_number ON dnc_list(phone_number);

-- Tenant-specific opt-out lists
CREATE INDEX idx_dnc_tenant_opted_out ON dnc_list(tenant_id, opted_out_at DESC);

-- Opt-out source analysis (call vs. manual)
CREATE INDEX idx_dnc_source ON dnc_list(opt_out_source);

-- Recent opt-outs (NFR-004: Opt-out propagation monitoring)
CREATE INDEX idx_dnc_opted_out_at ON dnc_list(opted_out_at DESC);

-- Comment
COMMENT ON TABLE dnc_list IS 'Do Not Call Registry: Irreversible opt-out list per tenant (CR-002, CR-009)';
COMMENT ON COLUMN dnc_list.opted_out_at IS 'Timestamp when opt-out was registered (from optOutTs in events)';
COMMENT ON COLUMN dnc_list.opt_out_source IS 'Origin: "call" (in-call intent detection) or "manual" (admin override)';
COMMENT ON COLUMN dnc_list.opt_out_call_id IS 'Reference to events.event_id where OPT_OUT outcome was recorded';

-- Row-Level Security (RLS) for Multi-Tenant Isolation
ALTER TABLE dnc_list ENABLE ROW LEVEL SECURITY;

CREATE POLICY dnc_tenant_isolation_policy ON dnc_list
    FOR ALL
    USING (tenant_id = current_setting('app.current_tenant_id')::UUID);

-- Grant permissions
GRANT SELECT, INSERT ON dnc_list TO service_role; -- INSERT for opt-out registration
GRANT SELECT ON dnc_list TO analytics_role; -- Read-only for compliance audits

-- Trigger: Update updated_at timestamp
CREATE OR REPLACE FUNCTION update_dnc_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER dnc_updated_at_trigger
    BEFORE UPDATE ON dnc_list
    FOR EACH ROW
    EXECUTE FUNCTION update_dnc_updated_at();

-- Compliance Constraint: Opt-out is irreversible (no DELETE without admin audit)
-- Enforced via application-layer policy + admin audit log (not in schema)
