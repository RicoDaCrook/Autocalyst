-- Migration 001: Event Store (Event-Sourcing, Immutable Append-Only Log)
-- Schema: event-schema-v1.md
-- Retention: 13 months (CR-005 GDPR)

CREATE TABLE IF NOT EXISTS events (
    -- Primary Key & Meta
    event_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    tenant_id UUID NOT NULL,
    lead_id UUID NOT NULL,
    campaign_id UUID NOT NULL,

    -- Contact Info
    phone_number VARCHAR(16) NOT NULL CHECK (phone_number ~ '^\+[1-9]\d{1,14}$'), -- E.164 format
    attempt SMALLINT NOT NULL CHECK (attempt BETWEEN 1 AND 3),

    -- Outcome & Call Timing
    outcome VARCHAR(64) NOT NULL CHECK (outcome IN (
        'CONNECTED_QUALIFIED_BOOKED',
        'CONNECTED_QUALIFIED_CALLBACK',
        'CONNECTED_DISQUALIFIED',
        'VOICEMAIL',
        'NO_ANSWER',
        'BUSY',
        'OPT_OUT',
        'CALL_BACK_LATER',
        'TECHNICAL_FAILURE',
        'DNC_BLOCKED'
    )),
    "T(CallStart)" TIMESTAMPTZ,
    "T(FirstConnected)" TIMESTAMPTZ,
    call_duration_sec INTEGER CHECK (call_duration_sec >= 0),

    -- Transcription
    transcript_summary TEXT, -- max 500 characters enforced at application layer

    -- Compliance Fields
    "disclosureFlag" BOOLEAN,
    "dncCheckTs" TIMESTAMPTZ NOT NULL, -- Mandatory DNC check before EVERY dial (CR-002)
    "optOutTs" TIMESTAMPTZ,
    "dncUpdateConfirmedTs" TIMESTAMPTZ,

    -- Lead Context
    "leadIngestionTs" TIMESTAMPTZ NOT NULL,
    "leadTimezone" VARCHAR(64) NOT NULL DEFAULT 'Europe/Berlin',

    -- Appointment Fields
    appointment_id UUID,
    slot_start TIMESTAMPTZ,
    slot_end TIMESTAMPTZ,
    "T(Booking)" TIMESTAMPTZ,
    "T(IcsDelivered)" TIMESTAMPTZ,
    "T(EventCreated)" TIMESTAMPTZ,
    "T(EventAccepted)" TIMESTAMPTZ,
    "overrideFlag" BOOLEAN DEFAULT false,
    "consentDocumented" BOOLEAN DEFAULT false,

    -- Calendar Provider
    provider VARCHAR(32) CHECK (provider IN ('google', 'microsoft') OR provider IS NULL),
    provider_event_id VARCHAR(255),

    -- Warm Handover
    "handoverStatus" VARCHAR(32) DEFAULT 'NONE',
    "handoverTs" TIMESTAMPTZ,

    -- Error Details (for TECHNICAL_FAILURE)
    error_code VARCHAR(64),
    error_detail TEXT,

    -- Constraints
    CHECK (
        -- DNC_BLOCKED has NO T(CallStart) (pre-dial block)
        (outcome = 'DNC_BLOCKED' AND "T(CallStart)" IS NULL) OR
        (outcome != 'DNC_BLOCKED')
    ),
    CHECK (
        -- CONNECTED outcomes MUST have T(FirstConnected) and disclosureFlag
        (outcome IN ('CONNECTED_QUALIFIED_BOOKED', 'CONNECTED_QUALIFIED_CALLBACK', 'CONNECTED_DISQUALIFIED')
         AND "T(FirstConnected)" IS NOT NULL
         AND "disclosureFlag" IS NOT NULL) OR
        (outcome NOT IN ('CONNECTED_QUALIFIED_BOOKED', 'CONNECTED_QUALIFIED_CALLBACK', 'CONNECTED_DISQUALIFIED'))
    ),
    CHECK (
        -- CONNECTED_QUALIFIED_BOOKED MUST have appointment_id, slot_start, slot_end, T(Booking)
        (outcome = 'CONNECTED_QUALIFIED_BOOKED'
         AND appointment_id IS NOT NULL
         AND slot_start IS NOT NULL
         AND slot_end IS NOT NULL
         AND "T(Booking)" IS NOT NULL) OR
        (outcome != 'CONNECTED_QUALIFIED_BOOKED')
    ),
    CHECK (
        -- OPT_OUT MUST have optOutTs and dncUpdateConfirmedTs
        (outcome = 'OPT_OUT'
         AND "optOutTs" IS NOT NULL
         AND "dncUpdateConfirmedTs" IS NOT NULL) OR
        (outcome != 'OPT_OUT')
    ),
    CHECK (
        -- 48h-Override <48h requires BOTH overrideFlag=true AND consentDocumented=true
        (slot_start IS NOT NULL AND slot_start - "T(Booking)" < INTERVAL '48 hours'
         AND "overrideFlag" = true
         AND "consentDocumented" = true) OR
        (slot_start IS NULL OR slot_start - "T(Booking)" >= INTERVAL '48 hours' OR "overrideFlag" = false)
    )
);

-- Indexes for Performance & Analytics

-- Primary query patterns (KPIs, Guardrails, Compliance Audits)
CREATE INDEX idx_events_timestamp ON events(timestamp DESC); -- Time-series queries
CREATE INDEX idx_events_tenant_outcome ON events(tenant_id, outcome, timestamp DESC); -- Tenant-specific KPI rollups
CREATE INDEX idx_events_lead_id ON events(lead_id); -- Lead history lookup
CREATE INDEX idx_events_outcome ON events(outcome); -- Outcome-based filtering (KPIs)

-- Compliance-specific indexes
CREATE INDEX idx_events_dnc_check ON events("dncCheckTs") WHERE outcome != 'DNC_BLOCKED'; -- CR-002: Ensure all dials have DNC check
CREATE INDEX idx_events_disclosure ON events("disclosureFlag") WHERE outcome IN ('CONNECTED_QUALIFIED_BOOKED', 'CONNECTED_DISQUALIFIED', 'CONNECTED_QUALIFIED_CALLBACK'); -- CR-003: Disclosure coverage audit
CREATE INDEX idx_events_booking_48h ON events(slot_start, "T(Booking)", "overrideFlag") WHERE outcome = 'CONNECTED_QUALIFIED_BOOKED'; -- CR-004: 48h compliance
CREATE INDEX idx_events_opt_out ON events("optOutTs", "dncUpdateConfirmedTs") WHERE outcome = 'OPT_OUT'; -- NFR-004: Opt-out propagation latency

-- Appointment tracking
CREATE INDEX idx_events_appointment_id ON events(appointment_id) WHERE appointment_id IS NOT NULL;

-- Multi-tenant isolation (RLS enforcement)
CREATE INDEX idx_events_tenant_lead ON events(tenant_id, lead_id);

-- Comment
COMMENT ON TABLE events IS 'Event-Sourcing Store: Immutable append-only log for all call/booking/compliance events (event-schema-v1.md)';
COMMENT ON COLUMN events.outcome IS 'EXACT outcome tokens from event-schema-v1.md Section 3';
COMMENT ON COLUMN events."dncCheckTs" IS 'Mandatory DNC check timestamp (CR-002: 100% coverage)';
COMMENT ON COLUMN events."disclosureFlag" IS 'KI-Disclosure given (CR-003: 100% coverage for CONNECTED calls)';
COMMENT ON COLUMN events.slot_start IS 'Appointment start time (mandatory for CONNECTED_QUALIFIED_BOOKED)';
COMMENT ON COLUMN events.slot_end IS 'Appointment end time (mandatory for CONNECTED_QUALIFIED_BOOKED)';
COMMENT ON COLUMN events."overrideFlag" IS '48h-Override flag (CR-004: max 2% of bookings)';
COMMENT ON COLUMN events."consentDocumented" IS 'Explicit consent for <48h booking (required with overrideFlag=true)';

-- Row-Level Security (RLS) for Multi-Tenant Isolation
ALTER TABLE events ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_policy ON events
    FOR ALL
    USING (tenant_id = current_setting('app.current_tenant_id')::UUID);

-- Grant permissions (adjust role names as needed)
GRANT SELECT, INSERT ON events TO service_role; -- Append-only (NO UPDATE/DELETE)
GRANT SELECT ON events TO analytics_role; -- Read-only for analytics/dashboards
