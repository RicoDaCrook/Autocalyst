---
schema_id: event-schema-v1
title: "Event Schema v1 (Single Source of Truth)"
version: v1
status: FINAL
date: 2025-10-18
---

# Event Schema v1 (Single Source of Truth)

## 1. Overview

**Event Schema v1** ist die zentrale Event-Struktur für alle Call-Events, Booking-Events und Compliance-Events in Autocalyst. Alle KPIs, Guardrails und Compliance-Metriken basieren auf diesem Schema.

**Design-Prinzipien:**
- **Event-Sourcing:** Immutable Append-Only Log (kein UPDATE/DELETE)
- **Single Source of Truth:** Alle Epics, Components und Tests referenzieren NUR dieses Schema
- **Backwards-Compatible:** Schema-Änderungen erfolgen via Versionierung (v1 → v2), alte Events bleiben gültig
- **Timestamp-Präzision:** ISO8601 mit Millisekunden + Timezone (z.B. `2025-10-20T10:15:30.123+02:00`)
- **Mandatory Fields:** `event_id`, `timestamp`, `tenant_id`, `lead_id`, `outcome`
- **Optional Fields:** Kontextabhängig (z.B. `appointment_id` nur bei CONNECTED_QUALIFIED_BOOKED)

**Retention:** 13 Monate (CR-005 GDPR), danach Anonymisierung (phone_number → hash, transcript_summary → gelöscht)

---

## 2. Event Fields (Core)

| Field | Type | Required | Description | Example |
|-------|------|----------|-------------|---------|
| `event_id` | UUID | ✅ | Eindeutige Event-ID | `"550e8400-e29b-41d4-a716-446655440000"` |
| `timestamp` | ISO8601 | ✅ | Event-Erstellungszeitpunkt (UTC) | `"2025-10-20T10:15:30.123Z"` |
| `tenant_id` | UUID | ✅ | Mandant (Multi-Tenant-Isolation) | `"tenant-abc123"` |
| `lead_id` | UUID | ✅ | Lead-Referenz | `"lead-xyz789"` |
| `campaign_id` | UUID | ✅ | Kampagnen-Referenz | `"campaign-001"` |
| `phone_number` | E.164 | ✅ | Angerufene Nummer | `"+4930123456789"` |
| `attempt` | Int (1-3) | ✅ | Versuchsnummer (Max 3) | `1` |
| `outcome` | ENUM | ✅ | Call-Ergebnis (siehe Section 3) | `"CONNECTED_QUALIFIED_BOOKED"` |
| `T(CallStart)` | ISO8601 | ⚠️ | Dial-Beginn (nur bei Dial-Attempts) | `"2025-10-20T10:15:30.000+02:00"` |
| `T(FirstConnected)` | ISO8601 | ⚠️ | Erste erfolgreiche Verbindung (nur bei CONNECTED) | `"2025-10-20T10:15:35.123+02:00"` |
| `call_duration_sec` | Int | ⚠️ | Gesprächsdauer in Sekunden (nur bei CONNECTED) | `180` |
| `transcript_summary` | String | ❌ | Zusammenfassung (max. 500 Zeichen, optional) | `"Lead interessiert an Produktdemo..."` |
| `disclosureFlag` | Boolean | ⚠️ | KI-Disclosure abgespielt (nur bei CONNECTED) | `true` |
| `dncCheckTs` | ISO8601 | ✅ | DNC-Check-Zeitpunkt (vor JEDEM Dial) | `"2025-10-20T10:15:29.999+02:00"` |
| `optOutTs` | ISO8601 | ⚠️ | Opt-Out-Zeitpunkt (nur bei outcome=OPT_OUT) | `"2025-10-20T10:16:00.000+02:00"` |
| `dncUpdateConfirmedTs` | ISO8601 | ⚠️ | DNC-Liste aktualisiert (nur bei OPT_OUT) | `"2025-10-20T10:16:04.567+02:00"` |
| `leadIngestionTs` | ISO8601 | ✅ | Lead-Upload-Zeitpunkt | `"2025-10-18T14:00:00.000+02:00"` |
| `leadTimezone` | String | ✅ | Lead-Zeitzone (CET/CEST MVP) | `"Europe/Berlin"` |
| `appointment_id` | UUID | ⚠️ | Termin-ID (nur bei CONNECTED_QUALIFIED_BOOKED) | `"appt-001"` |
| `slot_start` | ISO8601 | ⚠️ | Termin-Start (nur bei Bookings) | `"2025-10-22T10:00:00.000+02:00"` |
| `slot_end` | ISO8601 | ⚠️ | Termin-Ende (nur bei Bookings) | `"2025-10-22T11:00:00.000+02:00"` |
| `T(Booking)` | ISO8601 | ⚠️ | Terminbuchungs-Zeitpunkt | `"2025-10-20T10:17:00.000+02:00"` |
| `T(IcsDelivered)` | ISO8601 | ⚠️ | ICS-Zustellung per E-Mail | `"2025-10-20T10:17:05.123+02:00"` |
| `T(EventCreated)` | ISO8601 | ⚠️ | Kalender-Event erstellt (Google/MS) | `"2025-10-20T10:17:10.000+02:00"` |
| `T(EventAccepted)` | ISO8601 | ⚠️ | Attendee hat zugesagt | `"2025-10-20T15:00:00.000+02:00"` |
| `overrideFlag` | Boolean | ⚠️ | <48h-Override (nur bei Booking <48h) | `false` |
| `consentDocumented` | Boolean | ⚠️ | Consent für <48h dokumentiert | `false` |
| `handoverStatus` | ENUM | ⚠️ | Warm-Handover-Status (siehe ADR-006) | `"NONE"` |
| `handoverTs` | ISO8601 | ⚠️ | Handover-Request-Zeitpunkt | `null` |
| `provider` | String | ⚠️ | Calendar-Provider (google|microsoft) | `"google"` |
| `provider_event_id` | String | ⚠️ | Google/MS Event-ID | `"google_event_abc123"` |

**Legende:**
- ✅ = Pflichtfeld (immer)
- ⚠️ = Kontextabhängig (nur bei bestimmten Outcomes)
- ❌ = Optional

---

## 3. Outcome Enum (EXACT Tokens)

**WICHTIG:** Diese Tokens sind EXAKT definiert. Keine Wildcards, keine Erweiterungen ohne Schema-Migration.

| Outcome | Beschreibung | Mandatory Fields | Optional Fields |
|---------|--------------|------------------|-----------------|
| `CONNECTED_QUALIFIED_BOOKED` | Gespräch erfolgreich, qualifiziert, Termin gebucht | `T(CallStart)`, `T(FirstConnected)`, `call_duration_sec`, `disclosureFlag`, `appointment_id`, `slot_start`, `slot_end`, `T(Booking)` | `T(IcsDelivered)`, `T(EventCreated)`, `T(EventAccepted)`, `overrideFlag`, `consentDocumented` |
| `CONNECTED_QUALIFIED_CALLBACK` | Gespräch erfolgreich, qualifiziert, Lead möchte Rückruf | `T(CallStart)`, `T(FirstConnected)`, `call_duration_sec`, `disclosureFlag` | `handoverStatus`, `handoverTs` |
| `CONNECTED_DISQUALIFIED` | Gespräch erfolgreich, aber Lead nicht qualifiziert | `T(CallStart)`, `T(FirstConnected)`, `call_duration_sec`, `disclosureFlag` | `transcript_summary` |
| `VOICEMAIL` | Anrufbeantworter erkannt (AMD) | `T(CallStart)` | — |
| `NO_ANSWER` | Keine Antwort nach Timeout (30s) | `T(CallStart)` | — |
| `BUSY` | Besetzt-Signal | `T(CallStart)` | — |
| `OPT_OUT` | Lead hat Opt-Out während Gespräch gewünscht | `T(CallStart)`, `optOutTs`, `dncUpdateConfirmedTs` | `T(FirstConnected)`, `call_duration_sec` |
| `CALL_BACK_LATER` | Lead bittet um späteren Rückruf (nicht disqualifiziert) | `T(CallStart)`, `T(FirstConnected)`, `call_duration_sec`, `disclosureFlag` | — |
| `TECHNICAL_FAILURE` | Netzwerkfehler, Provider-Fehler, Timeout | `T(CallStart)` | `error_code`, `error_detail` |
| `DNC_BLOCKED` | DNC-Check blockiert Dial (pre-dial) | `dncCheckTs` | — (KEIN `T(CallStart)`, da kein Dial erfolgt) |

**Hinweis zu `TECHNICAL_FAILURE`:**
- Wird NIEMALS als CONNECTED gezählt (weder in Connect-Rate noch in Kontaktquote)
- Erscheint nur in Denominator "Dial Attempts" (Fehleranalyse)
- Triggert automatischen Retry (bis Max 3 Attempts)

---

## 4. Additional Event Types (Non-Outcome)

Diese Events sind **kein** Outcome, sondern ergänzende Events im Event-Stream:

| Event Type | Beschreibung | Fields |
|------------|--------------|--------|
| `CALL_INITIATED` | Dial gestartet (vor RINGING) | `event_id`, `timestamp`, `lead_id`, `T(CallStart)` |
| `CALL_CONNECTED` | Call beantwortet (vor DISCLOSURE) | `event_id`, `timestamp`, `lead_id`, `T(FirstConnected)` |
| `DISCLOSURE_GIVEN` | KI-Disclosure abgespielt (TCK-018) | `event_id`, `timestamp`, `lead_id`, `disclosureFlag=true`, `disclosure_given_ts` |
| `BOOKING_CREATED` | Termin gebucht (FR-011) | `event_id`, `timestamp`, `lead_id`, `appointment_id`, `slot_start`, `slot_end`, `T(Booking)`, `overrideFlag`, `consentDocumented` |
| `ICS_DELIVERED` | ICS per E-Mail versandt | `event_id`, `timestamp`, `appointment_id`, `T(IcsDelivered)` |
| `EVENT_CREATED` | Kalender-Event erstellt (Google/MS) | `event_id`, `timestamp`, `appointment_id`, `provider`, `provider_event_id`, `T(EventCreated)` |
| `EVENT_ACCEPTED` | Attendee hat zugesagt | `event_id`, `timestamp`, `appointment_id`, `T(EventAccepted)` |
| `REMINDER_SENT` | Reminder versandt (T-24h/T-2h) | `event_id`, `timestamp`, `appointment_id`, `reminderSentTs`, `type:"email|sms"` |
| `WARM_HANDOVER` | Handover an Human-Agent | `event_id`, `timestamp`, `lead_id`, `handoverStatus`, `handoverTs`, `dealer_id` |

---

## 5. Glossary (Timestamp-Konventionen)

| Timestamp | Bedeutung | Beispiel |
|-----------|-----------|----------|
| `T(CallStart)` | Dial-Beginn (Orchestrator → Telephony Gateway: `dial()`) | `"2025-10-20T10:15:30.000+02:00"` |
| `T(FirstConnected)` | Erste erfolgreiche Verbindung (Gateway Callback: `CONNECTED`) | `"2025-10-20T10:15:35.123+02:00"` |
| `T(Booking)` | Terminbuchungs-Zeitpunkt (Orchestrator → Calendar: `book()`) | `"2025-10-20T10:17:00.000+02:00"` |
| `T(IcsDelivered)` | ICS-Zustellung per SMTP | `"2025-10-20T10:17:05.123+02:00"` |
| `T(EventCreated)` | Kalender-Event erstellt (Google/MS API oder Webhook) | `"2025-10-20T10:17:10.000+02:00"` |
| `T(EventAccepted)` | Attendee hat Kalendereintrag akzeptiert (Webhook) | `"2025-10-20T15:00:00.000+02:00"` |
| `dncCheckTs` | DNC-Check-Zeitpunkt (VOR `T(CallStart)`) | `"2025-10-20T10:15:29.999+02:00"` |
| `optOutTs` | Opt-Out-Zeitpunkt (während Gespräch erkannt) | `"2025-10-20T10:16:00.000+02:00"` |
| `dncUpdateConfirmedTs` | DNC-Liste aktualisiert (SLO: P95 <5 Min. nach `optOutTs`) | `"2025-10-20T10:16:04.567+02:00"` |
| `leadIngestionTs` | Lead-Upload-Zeitpunkt (CSV-Import) | `"2025-10-18T14:00:00.000+02:00"` |

---

## 6. KPI Formulas (Event-Based)

Alle KPIs basieren direkt auf Event-Feldern. Beispiele:

### 6.1 North Star: Meetings/1.000 Leads (14d-Rolling)
```sql
SELECT
  COUNT(CASE WHEN outcome = 'CONNECTED_QUALIFIED_BOOKED'
             AND T(Booking) <= leadIngestionTs + INTERVAL '14 days'
        THEN 1 END) / (COUNT(DISTINCT lead_id) / 1000.0) AS meetings_per_1000_leads
FROM events
WHERE leadIngestionTs >= NOW() - INTERVAL '14 days';
```

### 6.2 Guardrail 1: 48h-Kontaktquote
```sql
SELECT
  COUNT(CASE WHEN outcome IN ('CONNECTED_QUALIFIED_BOOKED', 'CONNECTED_DISQUALIFIED', 'CONNECTED_QUALIFIED_CALLBACK')
             AND T(FirstConnected) <= leadIngestionTs + INTERVAL '48 hours'
        THEN 1 END) / COUNT(DISTINCT lead_id)::FLOAT AS contact_rate_48h
FROM events
WHERE leadIngestionTs >= NOW() - INTERVAL '7 days';
-- Target: 35–50%
```

### 6.3 Guardrail 4: Opt-Out-Fehlgriffe
```sql
SELECT
  COUNT(CASE WHEN outcome = 'OPT_OUT' AND T(CallStart) IS NOT NULL THEN 1 END)
  / COUNT(CASE WHEN T(CallStart) IS NOT NULL THEN 1 END)::FLOAT AS opt_out_miss_rate
FROM events
WHERE timestamp >= NOW() - INTERVAL '1 day';
-- Target: ≤0.5%
```

### 6.4 CR-003: KI-Disclosure Coverage
```sql
SELECT
  COUNT(CASE WHEN disclosureFlag = true THEN 1 END)
  / COUNT(*)::FLOAT AS disclosure_coverage
FROM events
WHERE outcome IN ('CONNECTED_QUALIFIED_BOOKED', 'CONNECTED_DISQUALIFIED', 'CONNECTED_QUALIFIED_CALLBACK')
  AND timestamp >= NOW() - INTERVAL '1 day';
-- Target: 100% (Alarm bei <99.9%)
```

### 6.5 CR-004: 48h Lead-Time Compliance
```sql
SELECT
  COUNT(CASE WHEN (slot_start - T(Booking) >= INTERVAL '48 hours')
                  AND overrideFlag = false
        THEN 1 END)
  / COUNT(*)::FLOAT AS compliance_48h
FROM events
WHERE outcome = 'CONNECTED_QUALIFIED_BOOKED'
  AND timestamp >= NOW() - INTERVAL '1 day';
-- Target: ≥98%
```

### 6.6 NFR-004: Opt-Out-Propagation-Latency P95
```sql
SELECT
  PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY EXTRACT(EPOCH FROM (dncUpdateConfirmedTs - optOutTs)))
  AS opt_out_latency_p95_sec
FROM events
WHERE outcome = 'OPT_OUT'
  AND dncUpdateConfirmedTs IS NOT NULL
  AND timestamp >= NOW() - INTERVAL '7 days';
-- Target: <300s (5 Min.)
```

---

## 7. Event Examples

### Example 1: CONNECTED_QUALIFIED_BOOKED (Happy Path)
```json
{
  "event_id": "550e8400-e29b-41d4-a716-446655440000",
  "timestamp": "2025-10-20T10:17:30.123Z",
  "tenant_id": "tenant-abc123",
  "lead_id": "lead-xyz789",
  "campaign_id": "campaign-001",
  "phone_number": "+4930123456789",
  "attempt": 1,
  "outcome": "CONNECTED_QUALIFIED_BOOKED",
  "T(CallStart)": "2025-10-20T10:15:30.000+02:00",
  "T(FirstConnected)": "2025-10-20T10:15:35.123+02:00",
  "call_duration_sec": 180,
  "transcript_summary": "Lead interested in solar demo, booked slot for Oct 22.",
  "disclosureFlag": true,
  "dncCheckTs": "2025-10-20T10:15:29.999+02:00",
  "leadIngestionTs": "2025-10-18T14:00:00.000+02:00",
  "leadTimezone": "Europe/Berlin",
  "appointment_id": "appt-001",
  "slot_start": "2025-10-22T10:00:00.000+02:00",
  "slot_end": "2025-10-22T11:00:00.000+02:00",
  "T(Booking)": "2025-10-20T10:17:00.000+02:00",
  "T(IcsDelivered)": "2025-10-20T10:17:05.123+02:00",
  "T(EventCreated)": "2025-10-20T10:17:10.000+02:00",
  "T(EventAccepted)": "2025-10-20T15:00:00.000+02:00",
  "overrideFlag": false,
  "consentDocumented": false,
  "provider": "google",
  "provider_event_id": "google_event_abc123",
  "handoverStatus": "NONE",
  "handoverTs": null
}
```

### Example 2: NO_ANSWER (Retry Scenario)
```json
{
  "event_id": "660e8400-e29b-41d4-a716-446655440001",
  "timestamp": "2025-10-20T10:16:00.000Z",
  "tenant_id": "tenant-abc123",
  "lead_id": "lead-xyz999",
  "campaign_id": "campaign-001",
  "phone_number": "+4930987654321",
  "attempt": 1,
  "outcome": "NO_ANSWER",
  "T(CallStart)": "2025-10-20T10:15:30.000+02:00",
  "T(FirstConnected)": null,
  "call_duration_sec": null,
  "transcript_summary": null,
  "disclosureFlag": null,
  "dncCheckTs": "2025-10-20T10:15:29.999+02:00",
  "leadIngestionTs": "2025-10-18T14:00:00.000+02:00",
  "leadTimezone": "Europe/Berlin",
  "appointment_id": null,
  "T(Booking)": null,
  "overrideFlag": null,
  "consentDocumented": null,
  "handoverStatus": "NONE",
  "handoverTs": null
}
```

### Example 3: DNC_BLOCKED (Pre-Dial Block)
```json
{
  "event_id": "770e8400-e29b-41d4-a716-446655440002",
  "timestamp": "2025-10-20T10:15:30.000Z",
  "tenant_id": "tenant-abc123",
  "lead_id": "lead-dnc-001",
  "campaign_id": "campaign-001",
  "phone_number": "+4930111222333",
  "attempt": 1,
  "outcome": "DNC_BLOCKED",
  "T(CallStart)": null,
  "T(FirstConnected)": null,
  "call_duration_sec": null,
  "transcript_summary": null,
  "disclosureFlag": null,
  "dncCheckTs": "2025-10-20T10:15:29.999+02:00",
  "leadIngestionTs": "2025-10-18T14:00:00.000+02:00",
  "leadTimezone": "Europe/Berlin",
  "appointment_id": null,
  "T(Booking)": null,
  "overrideFlag": null,
  "consentDocumented": null,
  "handoverStatus": "NONE",
  "handoverTs": null
}
```

### Example 4: OPT_OUT (Mid-Call)
```json
{
  "event_id": "880e8400-e29b-41d4-a716-446655440003",
  "timestamp": "2025-10-20T10:16:30.000Z",
  "tenant_id": "tenant-abc123",
  "lead_id": "lead-opt-out-001",
  "campaign_id": "campaign-001",
  "phone_number": "+4930444555666",
  "attempt": 1,
  "outcome": "OPT_OUT",
  "T(CallStart)": "2025-10-20T10:15:30.000+02:00",
  "T(FirstConnected)": "2025-10-20T10:15:35.123+02:00",
  "call_duration_sec": 45,
  "transcript_summary": "Lead requested opt-out: 'Bitte nie wieder anrufen!'",
  "disclosureFlag": true,
  "dncCheckTs": "2025-10-20T10:15:29.999+02:00",
  "optOutTs": "2025-10-20T10:16:00.000+02:00",
  "dncUpdateConfirmedTs": "2025-10-20T10:16:04.567+02:00",
  "leadIngestionTs": "2025-10-18T14:00:00.000+02:00",
  "leadTimezone": "Europe/Berlin",
  "appointment_id": null,
  "T(Booking)": null,
  "overrideFlag": null,
  "consentDocumented": null,
  "handoverStatus": "NONE",
  "handoverTs": null
}
```

---

**END OF EVENT SCHEMA v1**
