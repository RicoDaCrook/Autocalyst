---
epic_id: epic-05-compliance-dnc-disclosure
title: "M2+M3 Epic: Compliance (DNC, Disclosure, Opt-Out)"
tickets: [TCK-018, TCK-019]
phase: M2+M3
priority: P0
dependencies: [epic-03-telephony-voice-pipeline]
status: DRAFT
owner: dev-team
components: [component-dnc-manager, component-orchestrator]
adrs: []
---

# Epic 05: Compliance (DNC, Disclosure, Opt-Out)

## 1. Scope
Implementierung der drei zentralen Compliance-Mechanismen für M2+M3:
- **DNC (Do Not Call)**: Pre-Dial Check gegen Opt-Out-Liste, 100% Coverage (CR-002).
- **KI-Disclosure**: Obligatorische Ansage vor inhaltlichem Dialog, 100% Coverage (CR-003).
- **Opt-Out Handling**: In-Call Opt-Out Recognition, Update in ≤5 min (NFR-004), DNC-Sync.

**In-Scope:**
- TCK-018: Enforce KI-Disclosure in Orchestrator (DISCLOSURE Phase).
- TCK-019: Alert bei Disclosure-Miss (PagerDuty, Threshold ≤0.1%).
- DNC Manager: PostgreSQL-basiert, RLS-isoliert, API für Check/Update.
- Opt-Out Pipeline: LLM-Intent → DNC Update ≤5 min → Outcome `OPT_OUT`.
- Business-Hours Filter: Mo-Fr 08:00–18:00 CET/CEST, Feiertags-Kalender (CR-006).

**Out-of-Scope (M3):**
- GDPR Data Subject Access Requests (Post-M3).
- Multi-Kanal Opt-Out (SMS, Web) – nur Call-basiert in M3.
- Rechtliche Beratung; System liefert nur technische Werkzeuge.

## 2. User Stories
- **US-003** Als Nutzer möchte ich mich während des Gesprächs abmelden können (Opt-Out) und nie wieder kontaktiert werden.
- **US-007** Als System muss ich vor JEDEM inhaltlichen Dialog die KI-Disclosure abspielen (Rechtskonformität).
- **US-008** Als Compliance-Officer möchte ich täglich prüfen, dass 100% der Calls DNC-gecheckt wurden und ≥99.9% Disclosure erhalten haben.

## 3. Functional Requirements (FR)
- **FR-006 — DNC Pre-Dial Check:** Orchestrator ruft `is_opted_out(phone_number)` vor `dial()`. Bei `opted_out=true` → Event `DNC_BLOCKED`, kein Dial.
- **FR-007 — KI-Disclosure Enforcement:** Orchestrator-Phase `DISCLOSURE` spielt Disclosure-Ansage ab; `POST /calls/{id}/disclosure` setzt `disclosureFlag=true` im Event Store (TCK-018).
- **FR-009 — Opt-Out Recognition:** LLM erkennt Intent „Bitte nicht mehr anrufen"; Orchestrator setzt `optOutTs` und ruft den DNC Manager auf; nach Bestätigung wird `dncUpdateConfirmedTs` gesetzt; final wird das Outcome-Event `OPT_OUT` emittiert.
- **FR-015 — Business-Hours Filter:** Lead Queue filtert Leads für Dial nur Mo-Fr 08:00–18:00 (Tenant-TZ), Skip bei Feiertagen (CR-006).
- **FR-016 — Disclosure-Miss Alert:** Daily Audit: `COUNT(disclosureFlag=false AND outcome != DNC_BLOCKED) / COUNT(*) > 0.1%` → PagerDuty Alert (TCK-019).

## 4. Non-Functional Requirements (NFR)
- **NFR-004:** Opt-Out Propagation P95 <5 min (`dncUpdateConfirmedTs - optOutTs`).
- **NFR-008:** DNC Check Latency P95 <100ms (Index auf `phone_number`, Caching via Redis).
- **NFR-009:** Disclosure-Miss Rate ≤0.1% (täglich gemessen, 30-Tage-Rollup).

## 5. Compliance Requirements (CR)
- **CR-002 — DNC Coverage 100%:** Jeder Dial wird von DNC-Check begleitet; SQL-Audit: `COUNT(dncCheckTs IS NULL AND outcome != DNC_BLOCKED) = 0`.
- **CR-003 — KI-Disclosure 100%:** Bei `CONNECTED` Calls (exkl. `DNC_BLOCKED`, `NO_ANSWER`) muss `disclosureFlag=true`. Alert bei >0.1% Violations.
- **CR-006 — Business-Hours:** Calls nur Mo-Fr 08:00–18:00 CET/CEST, keine Feiertage. Metric: `business_hours_violations_total` (Target: 0).
- **CR-009 — Opt-Out Persistence:** `opted_out=true` irreversibel (nur manuelles Admin-Override mit Audit-Log).

## 6. Contracts (Service-intern)

**6.1 DNC Manager API**
- `GET /api/v1/dnc/check?phone_number=...&tenant_id=...`
  Response: `{ "opted_out": false, "opt_out_ts": null, "source": "call|manual" }`
- `POST /api/v1/dnc/optout`
  Request: `{ "phone_number", "tenant_id", "opt_out_call_id", "opt_out_ts" }`
  Response: `{ "status": "opted_out", "dncUpdateConfirmedTs": "ISO8601" }`

**6.2 Orchestrator Disclosure Enforcement**
- `POST /api/v1/calls/{call_id}/disclosure`
  Marks disclosure given; emits `DISCLOSURE_GIVEN` Event → `disclosureFlag=true`.

**6.3 Business-Hours Validator**
- `is_business_hours(dt: datetime, tz: str) -> bool`
  Returns `False` if weekday=Sat/Sun, hour<08 or >=18, or public holiday.

## 7. Event Schema Mapping (→ event-schema-v1.md)
- `dncCheckTs`: Timestamp DNC Check durchgeführt (pre-dial).
- `disclosureFlag`: Boolean, `true` = Disclosure abgespielt.
- `optOutTs`: Timestamp Opt-Out Request erkannt.
- `dncUpdateConfirmedTs`: Timestamp DNC DB Update bestätigt.
- Outcome `DNC_BLOCKED`: Dial verhindert wegen Opt-Out.
- Outcome `OPT_OUT`: Opt-Out während Gespräch erkannt.

## 8. Acceptance Criteria (Gherkin)

**AC-05-1: DNC Check blockiert Dial**
```gherkin
Given phone_number "+49301234567" opted_out=true in DNC DB
When Orchestrator startet Call für diese Nummer
Then DNC Check returns opted_out=true
And dial() wird NICHT ausgeführt
And Event emitted: outcome=DNC_BLOCKED, dncCheckTs set
```

**AC-05-2: KI-Disclosure vor Dialog (100%)**
```gherkin
Given Call status = CONNECTED
When Orchestrator Phase = DISCLOSURE
Then TTS spielt Disclosure-Ansage ab
And POST /calls/{id}/disclosure setzt disclosureFlag=true
And Phase wechselt zu QUALIFICATION erst danach
```

**AC-05-3: Opt-Out während Call**
```gherkin
Given Call in QUALIFICATION Phase
When LLM erkennt Intent "nicht mehr anrufen"
Then Orchestrator setzt optOutTs und ruft DNC Manager auf
And dncUpdateConfirmedTs - optOutTs <= 5 min (P95)
And finaler Outcome = OPT_OUT
```

**AC-05-4: Business-Hours Filter**
```gherkin
Given current time = 2025-10-20 19:00 Europe/Berlin (Mo, nach 18:00)
When Lead Queue selektiert Leads für Dial
Then COUNT(selected leads) = 0
And business_hours_violations_total = 0
```

**AC-05-5: Disclosure-Miss Alert (≤0.1%)**
```gherkin
Given 1000 Calls in letzten 24h mit outcome != DNC_BLOCKED
When 2 Calls haben disclosureFlag=false (0.2%)
Then Daily Audit triggert PagerDuty Alert
And Alert-Text: "Disclosure-Miss Rate 0.20% > Threshold 0.10%"
```

## 9. Sequence (Happy Path — DNC Check + Disclosure)

1. **Lead Queue** → Filtert Lead für Dial (Business-Hours Check → Mo-Fr 08:00–18:00).
2. **Orchestrator** → `GET /dnc/check?phone_number=...` → Response: `opted_out=false`.
3. Orchestrator → Event `DNC_CHECK_PASSED` mit `dncCheckTs`.
4. Orchestrator → `dial()` via Telephony Gateway.
5. Gateway → Callback `CONNECTED` → Orchestrator Phase = `DISCLOSURE`.
6. Orchestrator → TTS spielt Disclosure-Ansage: „Dieser Anruf wird von einer KI geführt."
7. Orchestrator → `POST /calls/{id}/disclosure` → Event `DISCLOSURE_GIVEN` mit `disclosureFlag=true`.
8. Orchestrator → Phase wechselt zu `QUALIFICATION` (Duplex STT↔LLM↔TTS).

**Opt-Out Path:**
9. LLM erkennt Intent „Bitte streichen Sie mich aus der Liste."
10. Orchestrator setzt `optOutTs` und ruft DNC Manager (`POST /dnc/optout`) auf.
11. Nach Bestätigung wird `dncUpdateConfirmedTs` gespeichert (SLO: ≤5 min P95).
12. Sofortiger Hangup; final wird das Outcome-Event `OPT_OUT` emittiert (enthält `optOutTs` & `dncUpdateConfirmedTs`).

## 10. Risks & Mitigations

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| **Disclosure nicht abgespielt** | Low | Critical | State Machine erzwingt DISCLOSURE Phase vor QUALIFICATION; Alert bei >0.1% Miss (TCK-019) |
| **DNC DB Downtime** | Low | High | Redis Cache (TTL 5 min); bei Cache-Miss + DB-Down → Dial blockieren (Fail-Safe) |
| **Opt-Out Propagation >5 min** | Medium | Medium | Async Job mit Backoff; Prometheus Metric `optout_propagation_delay_seconds_p95`; Alert bei >300s |
| **Business-Hours TZ-Fehler** | Medium | Medium | Einheitlich Tenant-TZ via `zoneinfo`; Tests mit DST-Wechsel; Feiertags-Kalender DE/AT/CH |
| **False Positive Opt-Out** | Medium | Low | LLM Confidence Threshold ≥0.8; Human-in-Loop bei 0.6–0.8; Log Intent für Post-Audit |

## 11. Dependencies
- **Epic-03** (Orchestrator State Machine für DISCLOSURE Phase).
- **component-dnc-manager** (PostgreSQL Table `dnc_list`, RLS, API).
- **component-orchestrator** (Disclosure Enforcement, Opt-Out Intent Recognition).
- **Event Store** (Event Schema v1 mit `disclosureFlag`, `dncCheckTs`, `optOutTs`).
- **Prometheus + PagerDuty** (Alert TCK-019: Disclosure-Miss >0.1%).

## 12. Test Plan

**12.1 Unit Tests**
- `is_opted_out(phone_number)`: Mock DB, prüfe `opted_out=true/false`.
- `is_business_hours(dt, tz)`: Kanten (07:59, 18:00, Samstag, Feiertag).
- LLM Opt-Out Intent Detection: 20 Testfälle (klar/mehrdeutig/negativ).

**12.2 Integration Tests**
- **DNC Check → Dial Block:** Opt-Out setzen → Call starten → erwarte `outcome=DNC_BLOCKED`, kein SIP-Dial.
- **Disclosure Enforcement:** Mock TTS → prüfe `disclosureFlag=true` nach DISCLOSURE Phase.
- **Opt-Out Propagation:** Simulate Intent → prüfe `dncUpdateConfirmedTs - optOutTs <= 5 min`.

**12.3 E2E Tests**
- **Scenario A — DNC Pass:** Neue Nummer → DNC Check Pass → Call läuft durch.
- **Scenario B — DNC Block:** Opted-Out Nummer → Dial blockiert, Outcome `DNC_BLOCKED`.
- **Scenario C — Disclosure + Opt-Out:** Call connected → Disclosure abgespielt → Nutzer sagt „nicht mehr anrufen" → Opt-Out gesetzt (Outcome `OPT_OUT`) → Re-Dial blockiert.

**12.4 Compliance Audit (Daily SQL)**
```sql
-- CR-002: DNC Coverage 100%
SELECT COUNT(*) AS violations
FROM events
WHERE outcome != 'DNC_BLOCKED'
  AND dncCheckTs IS NULL;
-- Expected: 0

-- CR-003: Disclosure Coverage ≥99.9%
SELECT
  COUNT(CASE WHEN disclosureFlag = false THEN 1 END)::float / COUNT(*) AS miss_rate
FROM events
WHERE outcome NOT IN ('DNC_BLOCKED', 'NO_ANSWER', 'BUSY');
-- Expected: ≤0.001 (0.1%)

-- NFR-004: Opt-Out Propagation P95 <5 min
SELECT percentile_cont(0.95) WITHIN GROUP (
  ORDER BY EXTRACT(EPOCH FROM (dncUpdateConfirmedTs - optOutTs))
) AS p95_seconds
FROM events
WHERE optOutTs IS NOT NULL;
-- Expected: ≤300s
```

**12.5 Alert Verification (TCK-019)**
- Simuliere 1000 Calls mit 2 Disclosure-Miss (0.2%) → erwarte PagerDuty Alert.
- Metric: `disclosure_miss_rate_daily` → Grafana Dashboard Panel.
