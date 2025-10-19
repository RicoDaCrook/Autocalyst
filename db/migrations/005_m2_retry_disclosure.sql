-- Autocalyst M2 - Retry + Disclosure Enhancements
-- Source: M2 Scope (TCK-014, TCK-015, TCK-016, TCK-018, TCK-019)
-- Date: 2025-10-18
-- Version: v0.2

-- =============================================================================
-- 1. TENANTS TABLE (TCK-016: Holiday handling with tenant_setting.holiday_state)
-- =============================================================================

CREATE TABLE IF NOT EXISTS tenants (
  tenant_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_name VARCHAR(255) NOT NULL,

  -- Business Settings
  business_hour_start INT DEFAULT 8 CHECK (business_hour_start >= 0 AND business_hour_start < 24),
  business_hour_end INT DEFAULT 18 CHECK (business_hour_end >= 0 AND business_hour_end <= 24),
  timezone VARCHAR(20) DEFAULT 'Europe/Berlin',  -- IANA timezone

  -- TCK-016 Phase 1: Holiday State (DE Bundesland for holiday calendar)
  -- Valid values: BW, BY, BE, BB, HB, HH, HE, MV, NI, NW, RP, SL, SN, ST, SH, TH
  holiday_state VARCHAR(2) CHECK (
    holiday_state IN ('BW', 'BY', 'BE', 'BB', 'HB', 'HH', 'HE', 'MV', 'NI', 'NW', 'RP', 'SL', 'SN', 'ST', 'SH', 'TH')
  ),

  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_tenants_holiday_state ON tenants(holiday_state);

-- Row-Level Security (RLS) - disabled for tenants table (only accessible by admin)
-- ALTER TABLE tenants ENABLE ROW LEVEL SECURITY;

COMMENT ON TABLE tenants IS 'M2: Tenant configuration including business hours and holiday_state (DE Bundesland)';
COMMENT ON COLUMN tenants.holiday_state IS 'TCK-016: DE Bundesland code for holiday calendar (e.g., BY=Bayern, NW=Nordrhein-Westfalen)';

-- Updated_at trigger
CREATE TRIGGER update_tenants_updated_at
BEFORE UPDATE ON tenants
FOR EACH ROW
EXECUTE FUNCTION update_updated_at_column();

-- =============================================================================
-- 2. DISCLOSURE TRACKING (TCK-018, TCK-019)
-- =============================================================================

-- Add disclosure_given_ts to leads table for audit trail
ALTER TABLE leads ADD COLUMN IF NOT EXISTS disclosure_given_ts TIMESTAMPTZ;

COMMENT ON COLUMN leads.disclosure_given_ts IS 'TCK-018: Timestamp when KI-Disclosure was given (must be set before BOOKING phase)';

-- =============================================================================
-- 3. ALERT EVENTS TABLE (TCK-019: Disclosure-Miss Alerts)
-- =============================================================================

CREATE TABLE IF NOT EXISTS alert_events (
  alert_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL,
  alert_type VARCHAR(50) NOT NULL CHECK (alert_type IN ('ALERT_DISCLOSURE_MISS', 'ALERT_DNC_VIOLATION', 'ALERT_SLA_BREACH')),

  severity VARCHAR(10) NOT NULL CHECK (severity IN ('INFO', 'WARNING', 'CRITICAL')),
  message TEXT NOT NULL,

  -- Context (JSON blob)
  context JSONB,

  -- Resolution tracking
  resolved BOOLEAN DEFAULT FALSE,
  resolved_at TIMESTAMPTZ,
  resolved_by UUID,

  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_alert_events_tenant_id ON alert_events(tenant_id);
CREATE INDEX IF NOT EXISTS idx_alert_events_type ON alert_events(alert_type);
CREATE INDEX IF NOT EXISTS idx_alert_events_created_at ON alert_events(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_alert_events_resolved ON alert_events(resolved) WHERE resolved = FALSE;

-- Row-Level Security (RLS)
ALTER TABLE alert_events ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_alert_events ON alert_events
  USING (tenant_id = current_setting('app.current_tenant_id', true)::UUID);

COMMENT ON TABLE alert_events IS 'TCK-019: System alerts for audit violations (Disclosure-Miss, DNC, SLA breaches)';
COMMENT ON COLUMN alert_events.alert_type IS 'ALERT_DISCLOSURE_MISS = >0.1% calls without disclosure, ALERT_DNC_VIOLATION = DNC call attempt, ALERT_SLA_BREACH = Handover/Booking SLA miss';

-- =============================================================================
-- 4. GERMAN HOLIDAYS REFERENCE TABLE (TCK-016 Phase 1)
-- =============================================================================

CREATE TABLE IF NOT EXISTS german_holidays (
  holiday_date DATE NOT NULL,
  holiday_state VARCHAR(2) NOT NULL,  -- DE Bundesland
  holiday_name VARCHAR(100) NOT NULL,

  PRIMARY KEY (holiday_date, holiday_state)
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_german_holidays_date ON german_holidays(holiday_date);
CREATE INDEX IF NOT EXISTS idx_german_holidays_state ON german_holidays(holiday_state);

COMMENT ON TABLE german_holidays IS 'TCK-016: German public holidays by Bundesland (loaded from external source or hardcoded for 2025-2026)';

-- =============================================================================
-- 5. SEED DATA - DEV TENANT + 2025 GERMAN HOLIDAYS (NW, BY only for M2)
-- =============================================================================

-- Insert default dev tenant
INSERT INTO tenants (tenant_id, tenant_name, business_hour_start, business_hour_end, timezone, holiday_state)
VALUES ('00000000-0000-0000-0000-000000000001', 'Dev Tenant', 8, 18, 'Europe/Berlin', 'NW')
ON CONFLICT (tenant_id) DO NOTHING;

-- Insert sample 2025 German holidays for NW (Nordrhein-Westfalen) and BY (Bayern)
-- Source: https://www.ferienwiki.de/feiertage/2025/nw

-- Nationwide holidays (all states)
INSERT INTO german_holidays (holiday_date, holiday_state, holiday_name) VALUES
  ('2025-01-01', 'NW', 'Neujahr'),
  ('2025-04-18', 'NW', 'Karfreitag'),
  ('2025-04-21', 'NW', 'Ostermontag'),
  ('2025-05-01', 'NW', 'Tag der Arbeit'),
  ('2025-05-29', 'NW', 'Christi Himmelfahrt'),
  ('2025-06-09', 'NW', 'Pfingstmontag'),
  ('2025-10-03', 'NW', 'Tag der Deutschen Einheit'),
  ('2025-12-25', 'NW', 'Weihnachtstag'),
  ('2025-12-26', 'NW', '2. Weihnachtstag'),

  ('2025-01-01', 'BY', 'Neujahr'),
  ('2025-01-06', 'BY', 'Heilige Drei Könige'),  -- BY-specific
  ('2025-04-18', 'BY', 'Karfreitag'),
  ('2025-04-21', 'BY', 'Ostermontag'),
  ('2025-05-01', 'BY', 'Tag der Arbeit'),
  ('2025-05-29', 'BY', 'Christi Himmelfahrt'),
  ('2025-06-09', 'BY', 'Pfingstmontag'),
  ('2025-06-19', 'BY', 'Fronleichnam'),  -- BY-specific
  ('2025-08-15', 'BY', 'Mariä Himmelfahrt'),  -- BY-specific (regional)
  ('2025-10-03', 'BY', 'Tag der Deutschen Einheit'),
  ('2025-11-01', 'BY', 'Allerheiligen'),  -- BY-specific
  ('2025-12-25', 'BY', 'Weihnachtstag'),
  ('2025-12-26', 'BY', '2. Weihnachtstag')
ON CONFLICT DO NOTHING;

-- =============================================================================
-- SCHEMA VERSION UPDATE
-- =============================================================================

INSERT INTO schema_version (version) VALUES ('v0.2')
ON CONFLICT (version) DO NOTHING;
