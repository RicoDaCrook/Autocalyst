-- Autocalyst MVP - Initial Database Schema (M0 Foundation)
-- Source: docs/tech-spec.md §3 (Datenbank-Schema)
-- Date: 2025-10-18
-- Version: v0.1

-- =============================================================================
-- 1. EVENTS TABLE (Event Schema v1, Append-Only, 13 months retention)
-- =============================================================================

CREATE TABLE events (
  event_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  tenant_id UUID NOT NULL,
  lead_id UUID NOT NULL,
  campaign_id UUID,
  phone_number VARCHAR(20),  -- E.164 format
  attempt_number INT CHECK (attempt_number IN (1, 2, 3)),

  -- Outcome Tokens (EXACT, NO WILDCARDS)
  outcome VARCHAR(50) CHECK (outcome IN (
    'CONNECTED_QUALIFIED_BOOKED',
    'CONNECTED_DISQUALIFIED',
    'CONNECTED_QUALIFIED_CALLBACK',
    'VOICEMAIL',
    'NO_ANSWER',
    'OPT_OUT',
    'CALL_BACK_LATER',
    'TECHNICAL_FAILURE'
  )),

  appointment_id UUID,
  appointment_slot TIMESTAMPTZ,
  call_duration_sec INT,
  transcript_summary TEXT,
  opt_out_detected BOOLEAN DEFAULT FALSE,
  dealer_id UUID,

  -- Timestamps (Event Schema v1)
  T_CallStart TIMESTAMPTZ,
  T_FirstConnected TIMESTAMPTZ,
  T_Booking TIMESTAMPTZ,
  T_IcsDelivered TIMESTAMPTZ,
  T_EventCreated TIMESTAMPTZ,
  T_EventAccepted TIMESTAMPTZ,
  disclosure_flag BOOLEAN DEFAULT FALSE,
  dnc_check_ts TIMESTAMPTZ,
  opt_out_ts TIMESTAMPTZ,
  dnc_update_confirmed_ts TIMESTAMPTZ,
  lead_ingestion_ts TIMESTAMPTZ,
  lead_timezone VARCHAR(10) DEFAULT 'CET',  -- CET/CEST

  -- Handover Fields (ADR-006: Flag, not separate outcome)
  handover_status VARCHAR(20) CHECK (handover_status IN ('NONE', 'REQUESTED', 'HANDOVER_ACCEPTED', 'FAILED')) DEFAULT 'NONE',
  handover_ts TIMESTAMPTZ,

  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  deleted_at TIMESTAMPTZ  -- Soft-delete (GDPR Art. 17)
);

-- Indexes for performance
CREATE INDEX idx_events_tenant_id ON events(tenant_id);
CREATE INDEX idx_events_lead_id ON events(lead_id);
CREATE INDEX idx_events_timestamp ON events(timestamp DESC);
CREATE INDEX idx_events_outcome ON events(outcome);
CREATE INDEX idx_events_T_Booking ON events(T_Booking) WHERE T_Booking IS NOT NULL;
CREATE INDEX idx_events_campaign_id ON events(campaign_id);

-- Row-Level Security (RLS) Policy (NFR-007: Multi-tenant isolation)
ALTER TABLE events ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_events ON events
  USING (tenant_id = current_setting('app.current_tenant_id', true)::UUID);

COMMENT ON TABLE events IS 'Immutable append-only event log (Event Schema v1); retention 13 months (NFR-006)';
COMMENT ON COLUMN events.outcome IS 'EXACT tokens only: CONNECTED_QUALIFIED_BOOKED, CONNECTED_DISQUALIFIED, CONNECTED_QUALIFIED_CALLBACK, VOICEMAIL, NO_ANSWER, OPT_OUT, CALL_BACK_LATER, TECHNICAL_FAILURE';
COMMENT ON COLUMN events.handover_status IS 'ADR-006: Handover tracked as flag (not separate outcome token)';

-- =============================================================================
-- 2. LEADS TABLE (Lead metadata & state machine)
-- =============================================================================

CREATE TABLE leads (
  lead_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL,
  campaign_id UUID NOT NULL,
  phone_number VARCHAR(20) NOT NULL,  -- E.164
  first_name VARCHAR(100),
  last_name VARCHAR(100),
  company VARCHAR(200),
  postal_code VARCHAR(10),  -- DE PLZ (5-stellig)
  email VARCHAR(255),

  -- State Machine
  state VARCHAR(20) CHECK (state IN ('PENDING', 'QUEUED', 'DIALING', 'CONNECTED', 'COMPLETED', 'DNC')) DEFAULT 'PENDING',
  attempts_count INT DEFAULT 0 CHECK (attempts_count <= 3),
  final_outcome VARCHAR(50),  -- Outcome from events table

  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes
CREATE INDEX idx_leads_tenant_id ON leads(tenant_id);
CREATE INDEX idx_leads_state ON leads(state);
CREATE INDEX idx_leads_phone_number ON leads(phone_number);
CREATE INDEX idx_leads_campaign_id ON leads(campaign_id);
CREATE UNIQUE INDEX idx_leads_tenant_phone_company ON leads(tenant_id, phone_number, company);  -- Dedupe

-- Row-Level Security (RLS)
ALTER TABLE leads ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_leads ON leads
  USING (tenant_id = current_setting('app.current_tenant_id', true)::UUID);

COMMENT ON TABLE leads IS 'Lead metadata & state machine (PENDING → QUEUED → DIALING → CONNECTED → COMPLETED/DNC)';
COMMENT ON COLUMN leads.attempts_count IS 'Max 3 attempts enforced (FR-002, FR-003)';

-- =============================================================================
-- 3. DNC_LIST TABLE (Do-Not-Call list, opt-out tracking)
-- =============================================================================

CREATE TABLE dnc_list (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  phone_number VARCHAR(20) NOT NULL,  -- E.164
  tenant_id UUID NOT NULL,
  opted_out_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  source VARCHAR(20) CHECK (source IN ('CALL', 'MANUAL', 'IMPORT')) DEFAULT 'CALL',
  reason TEXT,

  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes
CREATE UNIQUE INDEX idx_dnc_tenant_phone ON dnc_list(tenant_id, phone_number);
CREATE INDEX idx_dnc_opted_out_at ON dnc_list(opted_out_at DESC);

-- Row-Level Security (RLS)
ALTER TABLE dnc_list ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_dnc ON dnc_list
  USING (tenant_id = current_setting('app.current_tenant_id', true)::UUID);

COMMENT ON TABLE dnc_list IS 'DNC (Do-Not-Call) list; 100% compliance (CR-002), opt-out propagation P95 <5 min (NFR-004)';
COMMENT ON COLUMN dnc_list.source IS 'CALL = opt-out during call, MANUAL = admin added, IMPORT = CSV import';

-- Cache Strategy: Redis cache (dnc:{tenant_id}:{phone_number}) with TTL 5 min
-- On INSERT → invalidate Redis cache + broadcast to all Lead Queue Manager instances

-- =============================================================================
-- 4. HANDOVERS TABLE (Warm-Handover tracking)
-- =============================================================================

CREATE TABLE handovers (
  handover_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL,
  lead_id UUID NOT NULL,
  dealer_id UUID NOT NULL,
  handover_status VARCHAR(20) CHECK (handover_status IN ('REQUESTED', 'HANDOVER_ACCEPTED', 'FAILED')) DEFAULT 'REQUESTED',

  T_HandoverRequest TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  T_HumanContact TIMESTAMPTZ,  -- When SDR/BDR accepted handover
  context TEXT,  -- Lead summary, objections, etc.

  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes
CREATE INDEX idx_handovers_tenant_id ON handovers(tenant_id);
CREATE INDEX idx_handovers_dealer_id ON handovers(dealer_id);
CREATE INDEX idx_handovers_status ON handovers(handover_status);
CREATE INDEX idx_handovers_T_HandoverRequest ON handovers(T_HandoverRequest DESC);

-- Row-Level Security (RLS)
ALTER TABLE handovers ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_handovers ON handovers
  USING (tenant_id = current_setting('app.current_tenant_id', true)::UUID);

COMMENT ON TABLE handovers IS 'Warm-Handover tracking (FR-010, NFR-004); SLA P90 ≤10 Min (Business-Hours Mo–Fr 08:00–18:00)';
COMMENT ON COLUMN handovers.T_HumanContact IS 'Timestamp when SDR/BDR accepted handover (for SLA tracking)';

-- =============================================================================
-- 5. CALENDARS TABLE (Dealer calendar metadata & slot availability cache)
-- =============================================================================

CREATE TABLE calendars (
  calendar_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL,
  dealer_id UUID NOT NULL,
  provider VARCHAR(20) CHECK (provider IN ('GOOGLE', 'MICROSOFT', 'CALENDLY')) DEFAULT 'GOOGLE',

  -- OAuth tokens (AES-256 encrypted at application layer)
  oauth_access_token_encrypted TEXT,
  oauth_refresh_token_encrypted TEXT,
  oauth_expires_at TIMESTAMPTZ,

  calendar_external_id VARCHAR(255),  -- Google Calendar ID / Outlook Calendar ID

  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes
CREATE INDEX idx_calendars_tenant_id ON calendars(tenant_id);
CREATE INDEX idx_calendars_dealer_id ON calendars(dealer_id);

-- Row-Level Security (RLS)
ALTER TABLE calendars ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_calendars ON calendars
  USING (tenant_id = current_setting('app.current_tenant_id', true)::UUID);

COMMENT ON TABLE calendars IS 'Dealer calendar metadata (Google/Microsoft/Calendly OAuth2); tokens encrypted AES-256 (NFR-005)';
COMMENT ON COLUMN calendars.oauth_access_token_encrypted IS 'AES-256 encrypted (application-level); secrets rotation 90 days';

-- =============================================================================
-- 6. HELPER FUNCTIONS & TRIGGERS
-- =============================================================================

-- Updated_at trigger for leads
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER update_leads_updated_at
BEFORE UPDATE ON leads
FOR EACH ROW
EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_handovers_updated_at
BEFORE UPDATE ON handovers
FOR EACH ROW
EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_calendars_updated_at
BEFORE UPDATE ON calendars
FOR EACH ROW
EXECUTE FUNCTION update_updated_at_column();

-- =============================================================================
-- 7. INITIAL DATA (DEV ENVIRONMENT ONLY)
-- =============================================================================

-- Create a test tenant (for local development)
-- In production, tenants are created via API with DPA-Gate enforcement

-- Note: RLS requires setting app.current_tenant_id before INSERT/SELECT
-- Example: SET app.current_tenant_id = '00000000-0000-0000-0000-000000000001';

COMMENT ON DATABASE autocalyst IS 'Autocalyst MVP - AI-gestützte Outbound-Call-Plattform; Event-Sourcing, Multi-Tenant, GDPR-compliant';

-- =============================================================================
-- SCHEMA VERSION
-- =============================================================================

CREATE TABLE schema_version (
  version VARCHAR(10) PRIMARY KEY,
  applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO schema_version (version) VALUES ('v0.1');

COMMENT ON TABLE schema_version IS 'Database schema version tracking for migrations';
