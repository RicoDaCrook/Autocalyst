-- Daily Compliance Audit Queries
-- Referenced in: compliance-policies.md, event-schema-v1.md
-- Run via: psql -f tests/sql/audit_daily.sql

\echo '=== CR-002: DNC Coverage 100% ==='
SELECT
    COUNT(*) AS violations,
    CASE
        WHEN COUNT(*) = 0 THEN 'PASS ✓'
        ELSE 'FAIL ✗'
    END AS status
FROM events
WHERE outcome != 'DNC_BLOCKED'
  AND "dncCheckTs" IS NULL
  AND timestamp >= NOW() - INTERVAL '1 day';

\echo ''
\echo '=== CR-003: Disclosure Coverage ≥99.9% ==='
SELECT
    COUNT(CASE WHEN "disclosureFlag" = false THEN 1 END)::float / NULLIF(COUNT(*), 0) AS miss_rate,
    CASE
        WHEN COUNT(CASE WHEN "disclosureFlag" = false THEN 1 END)::float / NULLIF(COUNT(*), 0) <= 0.001 THEN 'PASS ✓'
        ELSE 'FAIL ✗'
    END AS status
FROM events
WHERE outcome IN ('CONNECTED_QUALIFIED_BOOKED', 'CONNECTED_DISQUALIFIED', 'CONNECTED_QUALIFIED_CALLBACK')
  AND timestamp >= NOW() - INTERVAL '1 day';

\echo ''
\echo '=== CR-004: 48h Lead-Time Compliance ≥98% ==='
SELECT
    COUNT(CASE
        WHEN (slot_start - "T(Booking)" >= INTERVAL '48 hours')
             AND "overrideFlag" = false
        THEN 1
    END)::float / NULLIF(COUNT(*), 0) AS compliance_48h,
    CASE
        WHEN COUNT(CASE
                WHEN (slot_start - "T(Booking)" >= INTERVAL '48 hours')
                     AND "overrideFlag" = false
                THEN 1
            END)::float / NULLIF(COUNT(*), 0) >= 0.98
        THEN 'PASS ✓'
        ELSE 'FAIL ✗'
    END AS status
FROM events
WHERE outcome = 'CONNECTED_QUALIFIED_BOOKED'
  AND timestamp >= NOW() - INTERVAL '1 day';

\echo ''
\echo '=== CR-006: Business-Hours Violations = 0 ==='
-- Note: This requires business_hours_violations_total metric from Prometheus
-- SQL equivalent checks if any calls occurred outside Mo-Fr 08:00-18:00
SELECT
    COUNT(*) AS violations,
    CASE
        WHEN COUNT(*) = 0 THEN 'PASS ✓'
        ELSE 'FAIL ✗'
    END AS status
FROM events
WHERE "T(CallStart)" IS NOT NULL
  AND (
      EXTRACT(DOW FROM "T(CallStart)" AT TIME ZONE "leadTimezone") IN (0, 6) -- Sat/Sun
      OR EXTRACT(HOUR FROM "T(CallStart)" AT TIME ZONE "leadTimezone") < 8
      OR EXTRACT(HOUR FROM "T(CallStart)" AT TIME ZONE "leadTimezone") >= 18
  )
  AND timestamp >= NOW() - INTERVAL '1 day';

\echo ''
\echo '=== NFR-004: Opt-Out Propagation P95 <5 min ==='
SELECT
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY EXTRACT(EPOCH FROM ("dncUpdateConfirmedTs" - "optOutTs"))
    ) AS p95_seconds,
    CASE
        WHEN PERCENTILE_CONT(0.95) WITHIN GROUP (
                ORDER BY EXTRACT(EPOCH FROM ("dncUpdateConfirmedTs" - "optOutTs"))
            ) <= 300
        THEN 'PASS ✓'
        ELSE 'FAIL ✗'
    END AS status
FROM events
WHERE outcome = 'OPT_OUT'
  AND "dncUpdateConfirmedTs" IS NOT NULL
  AND timestamp >= NOW() - INTERVAL '7 days';

\echo ''
\echo '=== Guardrail 4: Opt-Out Miss Rate ≤0.5% ==='
SELECT
    COUNT(CASE WHEN outcome = 'OPT_OUT' AND "T(CallStart)" IS NOT NULL THEN 1 END)::float
    / NULLIF(COUNT(CASE WHEN "T(CallStart)" IS NOT NULL THEN 1 END), 0) AS opt_out_miss_rate,
    CASE
        WHEN COUNT(CASE WHEN outcome = 'OPT_OUT' AND "T(CallStart)" IS NOT NULL THEN 1 END)::float
             / NULLIF(COUNT(CASE WHEN "T(CallStart)" IS NOT NULL THEN 1 END), 0) <= 0.005
        THEN 'PASS ✓'
        ELSE 'FAIL ✗'
    END AS status
FROM events
WHERE timestamp >= NOW() - INTERVAL '1 day';

\echo ''
\echo '=== Summary: Events (Last 24h) ==='
SELECT
    outcome,
    COUNT(*) AS count,
    ROUND(COUNT(*)::decimal / SUM(COUNT(*)) OVER () * 100, 2) AS percentage
FROM events
WHERE timestamp >= NOW() - INTERVAL '1 day'
GROUP BY outcome
ORDER BY count DESC;
