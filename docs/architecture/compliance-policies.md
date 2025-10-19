---
doc_id: compliance-policies
title: "Compliance Policies & Mechanisms"
phase: M2+M3
tickets: [TCK-018, TCK-019]
status: DRAFT
related_components: [component-dnc-manager, component-orchestrator, component-calendar-integration]
---

# Compliance Policies & Mechanisms

**Purpose:** Zentrale Dokumentation aller Compliance-Mechanismen (DNC, Disclosure, 48h-Rule, Business-Hours) mit technischen Details, Enforcement-Points und Verification-Queries.

**Related Tickets:** TCK-018 (KI-Disclosure), TCK-019 (Disclosure-Miss Alert)

**Related Requirements:** CR-002 (DNC 100%), CR-003 (Disclosure 100%), CR-004 (48h Lead-Time ≥98%), CR-006 (Business-Hours)

---

## 1. DNC Compliance (100%, CR-002)

**Requirement:** Keine Anrufe an opted-out Leads (100% Coverage). Opt-Out-Fehlgriffe ≤0.5% (täglich).

### 1.1 Mechanism

**Pre-Call DNC-Check (Hard Block):**
1. **Enforcement-Point:** Lead Queue Manager (vor `enqueue()` in Call-Queue)
2. **Process:**
   - Lead-Ingestion (CSV-Upload) → DNC-Check für ALLE Leads
   - Lead Queue Manager ruft `DNC_List_Manager.is_opted_out(phone_number, tenant_id)` VOR `enqueue()`
   - Wenn `is_opted_out() == true` → Lead wird NICHT in Queue aufgenommen
   - Event emittiert: `outcome='DNC_BLOCKED'`, `dncCheckTs` gesetzt, KEIN `T(CallStart)`

**In-Call Opt-Out Detection (Real-Time):**
1. **Enforcement-Point:** Orchestrator (während QUALIFICATION-Phase)
2. **Process:**
   - STT liefert Final Hypothesis → LLM analysiert Intent
   - Opt-Out-Keywords: `["nie wieder anrufen", "nicht mehr kontaktieren", "aus Liste streichen", "opt-out", "abmelden"]`
   - Bei Opt-Out-Intent → Orchestrator:
     - Setzt `optOutTs` (aktueller Timestamp)
     - Ruft `DNC_List_Manager.add_to_dnc(phone_number, tenant_id, source='CALL')` auf
     - Wartet auf Bestätigung → `dncUpdateConfirmedTs` gesetzt
     - Event emittiert: `outcome='OPT_OUT'`, `optOutTs`, `dncUpdateConfirmedTs`
     - Call wird beendet: "Verstanden, wir werden Sie nicht mehr kontaktieren. Auf Wiederhören."

**DNC-List Propagation (NFR-004: P95 <5 Min.):**
1. **Architecture:**
   - DNC-Liste in PostgreSQL (`dnc_list` Table mit `tenant_id`, `phone_number`, `opted_out_at`)
   - In-Memory-Cache (Redis): Key `dnc:{tenant_id}:{phone_number}` (TTL 5 Min.)
   - Cache-Invalidierung: Bei neuem Opt-Out → Redis-Key gelöscht, alle Lead-Queue-Manager-Instanzen benachrichtigt (Pub/Sub)
2. **SLO-Enforcement:**
   - Target: `dncUpdateConfirmedTs - optOutTs` P95 <5 Min.
   - Monitoring: Prometheus-Metrik `dnc_propagation_latency_seconds` (P50, P95, P99)
   - Alert: Wenn P95 >300s (5 Min.) über 3 Messungen → PagerDuty

**Multi-Tenant Isolation:**
- DNC-Liste ist tenant-scoped: `(tenant_id, phone_number)` UNIQUE Constraint
- Opt-Out bei Tenant A blockiert NUR Tenant A, NICHT andere Tenants (außer explizit gewünscht)

### 1.2 Verification

**Pre-Deployment:**
1. **Unit-Test:** `test_dnc_check_blocks_opted_out_lead()`
   - Given: Lead auf DNC-Liste
   - When: `Lead_Queue_Manager.enqueue(lead)`
   - Then: Lead wird NICHT in Queue aufgenommen, Event `DNC_BLOCKED` emittiert

2. **Integration-Test:** `test_opt_out_during_call_propagates_to_dnc_list()`
   - Given: CONNECTED-Call läuft
   - When: Lead sagt "Nie wieder anrufen"
   - Then: `optOutTs` gesetzt, DNC-Liste updated, `dncUpdateConfirmedTs` binnen 5 Min.

**Post-Deployment (Täglich):**
1. **Audit-Query (Opt-Out-Fehlgriffe ≤0.5%):**
   ```sql
   SELECT
     COUNT(CASE WHEN outcome = 'OPT_OUT' AND T(CallStart) IS NOT NULL THEN 1 END)
     / COUNT(CASE WHEN T(CallStart) IS NOT NULL THEN 1 END)::FLOAT AS opt_out_miss_rate
   FROM events
   WHERE timestamp >= NOW() - INTERVAL '1 day';
   -- Target: ≤0.005 (0.5%)
   -- Alert: Wenn >0.005 → Eskalation
   ```

2. **DNC-Coverage-Query (100%):**
   ```sql
   SELECT
     COUNT(CASE WHEN dncCheckTs IS NOT NULL THEN 1 END)
     / COUNT(*)::FLOAT AS dnc_coverage
   FROM events
   WHERE T(CallStart) IS NOT NULL
     AND timestamp >= NOW() - INTERVAL '1 day';
   -- Target: 1.0 (100%)
   -- Alert: Wenn <1.0 → sofortiger Stopp + Root-Cause
   ```

3. **Opt-Out-Propagation-Latency (P95 <5 Min.):**
   ```sql
   SELECT
     PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY EXTRACT(EPOCH FROM (dncUpdateConfirmedTs - optOutTs)))
     AS opt_out_latency_p95_sec
   FROM events
   WHERE outcome = 'OPT_OUT'
     AND dncUpdateConfirmedTs IS NOT NULL
     AND timestamp >= NOW() - INTERVAL '7 days';
   -- Target: <300s (5 Min.)
   -- Alert: Wenn ≥300s → Check Redis/Pub-Sub
   ```

---

## 2. AI Disclosure (100%, CR-003)

**Requirement:** Bei ALLEN CONNECTED-Calls (outcome IN ['CONNECTED_QUALIFIED_BOOKED', 'CONNECTED_DISQUALIFIED', 'CONNECTED_QUALIFIED_CALLBACK']) MUSS Disclosure abgespielt werden (`disclosureFlag=true`). Disclosure-Miss ≤0.1%.

### 2.1 Mechanism

**Orchestrator-Phase DISCLOSURE (Enforced):**
1. **Enforcement-Point:** Orchestrator State Machine (Phase DISCLOSURE nach CONNECTED)
2. **Transition-Rule (Hard Block):**
   ```python
   if current_phase == 'CONNECTED':
       next_phase = 'DISCLOSURE'  # IMMER, keine Ausnahmen

   if current_phase == 'DISCLOSURE':
       # Disclosure-Text abspielen (TTS)
       play_disclosure_text()
       set_disclosure_flag(True)  # Pflicht
       next_phase = 'QUALIFICATION'  # Nur wenn disclosureFlag=True
   ```

3. **Disclosure-Text (DE, MVP):**
   ```
   "Guten Tag, hier spricht ein KI-Assistent von Autocalyst.
   Dieses Gespräch dient der Terminvereinbarung für unseren Katalysator-Service.
   Sind Sie damit einverstanden?"
   ```
   - Länge: ~15 Sekunden
   - TTS-Cache: Pre-generiert (ADR-003), Latenz <100ms
   - Barge-In erlaubt: Lead kann unterbrechen ("Ja", "Nein", "Opt-Out")

4. **Event-Logging:**
   - Nach Disclosure-TTS abgespielt → Orchestrator ruft `POST /calls/{id}/disclosure` auf
   - Event `DISCLOSURE_GIVEN` emittiert: `{ event_id, timestamp, lead_id, disclosureFlag: true, disclosure_given_ts }`
   - Bei JEDEM finalen `CALL_OUTCOME`-Event mit outcome IN ['CONNECTED_*'] MUSS `disclosureFlag=true` sein

**Fallback bei TTS-Fehler (Graceful Degradation):**
- Wenn TTS-Disclosure fehlschlägt (Timeout, Provider-Down):
  - Call wird NICHT fortgesetzt → Immediate Hangup
  - Event: `outcome='TECHNICAL_FAILURE'`, `disclosureFlag=null`, `error_detail='TTS_DISCLOSURE_FAILED'`
  - Retry-Logik (Attempt 2/3) startet neu mit frischem Disclosure-Versuch

### 2.2 Verification

**Pre-Deployment:**
1. **Unit-Test:** `test_disclosure_flag_set_on_connected()`
   - Given: Call CONNECTED
   - When: Orchestrator Phase = DISCLOSURE
   - Then: `disclosureFlag=true` im Event, Phase → QUALIFICATION

2. **Integration-Test:** `test_disclosure_played_on_connect()`
   - Given: Real Call zu Testlead
   - When: Call beantwortet
   - Then: TTS-Disclosure abgespielt, Event `DISCLOSURE_GIVEN`, `disclosureFlag=true`

**Post-Deployment (Täglich):**
1. **Disclosure-Coverage-Query (100%):**
   ```sql
   SELECT
     COUNT(CASE WHEN disclosureFlag = true THEN 1 END)
     / COUNT(*)::FLOAT AS disclosure_coverage
   FROM events
   WHERE outcome IN ('CONNECTED_QUALIFIED_BOOKED', 'CONNECTED_DISQUALIFIED', 'CONNECTED_QUALIFIED_CALLBACK')
     AND timestamp >= NOW() - INTERVAL '1 day';
   -- Target: 1.0 (100%)
   -- Alert: Wenn <0.999 (99.9%) → Alarm (TCK-019)
   ```

2. **Disclosure-Miss-Alert (TCK-019):**
   ```sql
   SELECT
     COUNT(CASE WHEN disclosureFlag != true OR disclosureFlag IS NULL THEN 1 END)
     / COUNT(*)::FLOAT AS disclosure_miss_rate
   FROM events
   WHERE outcome IN ('CONNECTED_QUALIFIED_BOOKED', 'CONNECTED_DISQUALIFIED', 'CONNECTED_QUALIFIED_CALLBACK')
     AND timestamp >= NOW() - INTERVAL '1 day';
   -- Target: ≤0.001 (0.1%)
   -- Alert: Wenn ≥0.001 → Kampagnen-Stopp + Manual-Review
   ```

3. **Disclosure-TTS-Latency (P95):**
   ```sql
   SELECT
     PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY EXTRACT(EPOCH FROM (disclosure_given_ts - T(FirstConnected))))
     AS disclosure_latency_p95_sec
   FROM events
   WHERE outcome IN ('CONNECTED_QUALIFIED_BOOKED', 'CONNECTED_DISQUALIFIED', 'CONNECTED_QUALIFIED_CALLBACK')
     AND disclosure_given_ts IS NOT NULL
     AND timestamp >= NOW() - INTERVAL '7 days';
   -- Target: <2s (TTS-Cache <100ms + Network)
   -- Alert: Wenn ≥5s → Check TTS-Provider
   ```

---

## 3. 48-Hour Booking Lead-Time (≥98%, CR-004)

**Requirement:** Mindestens 98% aller Termine OHNE `overrideFlag=true` müssen ≥48h in der Zukunft liegen. Ausnahmen (<48h) nur mit `overrideFlag=true AND consentDocumented=true` (max. 2%).

### 3.1 Mechanism

**Server-Side Filter (Calendar Service):**
1. **Enforcement-Point:** Calendar Integration (`GET /api/v1/calendar/slots`)
2. **Process:**
   - Request: `GET /calendar/slots?tenant_id=X&range_start=NOW&range_end=NOW+7d&min_lead_time=48h`
   - Calendar Service berechnet: `min_slot_start = NOW() + 48 hours` (Tenant-Timezone `Europe/Berlin`)
   - Google/MS Calendar API: `freebusy.query` mit Filter `timeMin >= min_slot_start`
   - Response: Nur Slots mit `start >= NOW() + 48h`
   - Verifikation: `COUNT(slots WHERE start < NOW()+48h) = 0`

**Booking-Compliance-Check (Orchestrator):**
1. **Enforcement-Point:** Orchestrator (`POST /api/v1/calls/{id}/booking`)
2. **Process (Standard: overrideFlag=false):**
   ```python
   if slot_start < NOW() + timedelta(hours=48):
       if overrideFlag != True or consentDocumented != True:
           raise HTTP_400("Slots <48h require overrideFlag=true AND consentDocumented=true")

   # Booking erlaubt
   create_booking(slot_start, overrideFlag, consentDocumented)
   emit_event(outcome='CONNECTED_QUALIFIED_BOOKED', overrideFlag, consentDocumented)
   ```

3. **Override-Szenario (<48h mit Consent):**
   - Orchestrator fragt Lead: "Wir empfehlen 48 Stunden Vorlauf. Sind Sie sicher, dass morgen passt?"
   - Lead bestätigt: "Ja, das passt mir besser."
   - LLM setzt: `overrideFlag=true, consentDocumented=true`
   - Event: `BOOKING_CREATED` mit `overrideFlag=true, consentDocumented=true`

**Timezone-Handling:**
- Alle Slots relativ zu Lead-Timezone (`Europe/Berlin` MVP)
- Business-Hours-Gate: Slots nur Mo–Fr 08:00–18:00 (Lead-lokal)
- 48h-Berechnung: `slot_start >= leadIngestionTs + 48h` (kontinuierlich, kein "2 volle Kalendertage")

### 3.2 Verification

**Pre-Deployment:**
1. **Unit-Test:** `test_calendar_slots_respect_48h_rule()`
   - Given: `NOW = 2025-10-20 10:00 Europe/Berlin`
   - When: `GET /calendar/slots?min_lead_time=48h&range=next 7 days`
   - Then: All `slots[].start >= 2025-10-22 10:00`, `COUNT(slots WHERE start < 2025-10-22 10:00) = 0`

2. **Integration-Test:** `test_booking_rejects_sub_48h_without_override()`
   - Given: Slot = `2025-10-21 14:00` (28h, <48h)
   - When: `POST /calendar/book` (overrideFlag=false)
   - Then: `400 Bad Request`

3. **Integration-Test:** `test_booking_accepts_sub_48h_with_override_and_consent()`
   - Given: Slot = `2025-10-21 14:00` (28h, <48h)
   - When: `POST /calendar/book` (overrideFlag=true, consentDocumented=true)
   - Then: `200 OK`, Event mit `overrideFlag=true`

**Post-Deployment (Täglich):**
1. **48h-Compliance-Query (≥98%):**
   ```sql
   SELECT
     COUNT(CASE WHEN (T(Booking) >= leadIngestionTs + INTERVAL '48 hours')
                     AND overrideFlag = false
           THEN 1 END)
     / COUNT(CASE WHEN overrideFlag = false THEN 1 END)::FLOAT AS compliance_48h
   FROM events
   WHERE outcome = 'CONNECTED_QUALIFIED_BOOKED'
     AND timestamp >= NOW() - INTERVAL '1 day';
   -- Target: ≥0.98 (98%)
   -- Alert: Wenn <0.98 → Manual-Review + Bug-Fix
   ```

2. **Override-Exception-Rate (≤2%):**
   ```sql
   SELECT
     COUNT(CASE WHEN overrideFlag = true AND consentDocumented = true THEN 1 END)
     / COUNT(*)::FLOAT AS override_exception_rate
   FROM events
   WHERE outcome = 'CONNECTED_QUALIFIED_BOOKED'
     AND timestamp >= NOW() - INTERVAL '1 day';
   -- Target: ≤0.02 (2%)
   -- Alert: Wenn >0.02 → Trend-Analyse (zu viele Overrides?)
   ```

3. **Invalid-Override-Query (MUSS 0 sein):**
   ```sql
   SELECT COUNT(*) AS invalid_overrides
   FROM events
   WHERE outcome = 'CONNECTED_QUALIFIED_BOOKED'
     AND T(Booking) < leadIngestionTs + INTERVAL '48 hours'
     AND (overrideFlag != true OR consentDocumented != true)
     AND timestamp >= NOW() - INTERVAL '1 day';
   -- Target: 0
   -- Alert: Wenn >0 → Critical Bug (Bypass der Compliance-Logic)
   ```

---

## 4. Business-Hours Clock (CR-006)

**Requirement:** Calls nur Mo–Fr 08:00–18:00 (Lead-Zeitzone `Europe/Berlin` MVP). Keine Calls an Wochenenden oder DE-Feiertagen.

### 4.1 Mechanism

**Scheduler-Enforcement (Campaign Scheduler):**
1. **Enforcement-Point:** Campaign Scheduler (beim `schedule_call()`)
2. **Process:**
   - Lead-Queue liefert nächsten Lead mit `leadTimezone='Europe/Berlin'`
   - Scheduler berechnet `scheduled_time` (Attempt 1: NOW; Attempt 2: T+3–4h; Attempt 3: T+48h)
   - **Business-Hours-Gate:**
     ```python
     def is_business_hours(dt: datetime, tz: str) -> bool:
         local_dt = dt.astimezone(ZoneInfo(tz))
         weekday = local_dt.weekday()  # 0=Monday, 6=Sunday
         hour = local_dt.hour

         if weekday >= 5:  # Saturday (5) or Sunday (6)
             return False

         if hour < 8 or hour >= 18:
             return False

         if is_public_holiday(local_dt.date(), tz):
             return False

         return True

     if not is_business_hours(scheduled_time, lead.timezone):
         scheduled_time = next_business_hour_slot(scheduled_time, lead.timezone)
     ```

3. **Retry-Verschiebung (Wochenende/Feiertag):**
   - Beispiel: Attempt 1 = Freitag 17:00 → NO_ANSWER
   - Retry-Logik berechnet: Attempt 2 = Freitag 20:00 (T+3h)
   - Business-Hours-Gate: Freitag 20:00 = außerhalb 08:00–18:00 → Verschieben auf Montag 08:00
   - Event: `attempt=2`, `T(CallStart)=Montag 08:00`

**Feiertags-Handling (PLZ → Bundesland):**
1. **Datenquelle:** Statische Feiertags-Tabelle (DB-Table `public_holidays`)
   ```sql
   CREATE TABLE public_holidays (
       date DATE,
       bundesland VARCHAR(2),  -- 'BY', 'NW', 'BE', etc.
       name VARCHAR(100)
   );
   ```
   - Beispiel: `('2025-10-03', 'BY', 'Tag der Deutschen Einheit')`
   - Update-Prozess: Jährlich via Config-File (CSV-Import)

2. **PLZ → Bundesland-Mapping:**
   ```python
   def get_bundesland_from_plz(plz: str) -> str:
       prefix = int(plz[:2])
       mapping = {
           (10, 19): 'BE',  # Berlin
           (20, 27): 'HH',  # Hamburg
           (80, 89): 'BY',  # Bayern (München)
           # ... (weitere Mappings)
       }
       for (start, end), bl in mapping.items():
           if start <= prefix <= end:
               return bl
       return 'DE'  # Default: Bundesweite Feiertage

   bundesland = get_bundesland_from_plz(lead.plz)
   if is_public_holiday(scheduled_time.date(), bundesland):
       scheduled_time = next_business_day(scheduled_time, bundesland)
   ```

**Monitoring:**
- Prometheus-Metrik: `calls_scheduled_outside_business_hours_total` (sollte 0 sein)
- Alert: Wenn >0 über 5 Min. → Check Scheduler-Logic

### 4.2 Verification

**Pre-Deployment:**
1. **Unit-Test:** `test_scheduler_respects_business_hours()`
   - Given: `NOW = Freitag 17:30`
   - When: Schedule Retry (T+3h = Freitag 20:30)
   - Then: `scheduled_time = Montag 08:00`

2. **Unit-Test:** `test_scheduler_respects_public_holidays()`
   - Given: `NOW = 2025-10-02 10:00` (Tag vor Feiertag 03.10.)
   - When: Schedule Retry (T+24h = 2025-10-03 10:00)
   - Then: `scheduled_time = 2025-10-06 08:00` (Montag nach Feiertag)

**Post-Deployment (Täglich):**
1. **Business-Hours-Compliance-Query (100%):**
   ```sql
   SELECT COUNT(*) AS calls_outside_business_hours
   FROM events
   WHERE T(CallStart) IS NOT NULL
     AND (
       EXTRACT(DOW FROM T(CallStart) AT TIME ZONE 'Europe/Berlin') IN (0, 6)  -- Weekend
       OR EXTRACT(HOUR FROM T(CallStart) AT TIME ZONE 'Europe/Berlin') < 8
       OR EXTRACT(HOUR FROM T(CallStart) AT TIME ZONE 'Europe/Berlin') >= 18
     )
     AND timestamp >= NOW() - INTERVAL '7 days';
   -- Target: 0
   -- Alert: Wenn >0 → Critical Bug in Scheduler
   ```

2. **Holiday-Check-Query (Manual, vor Feiertagen):**
   ```sql
   SELECT date, bundesland, name
   FROM public_holidays
   WHERE date >= NOW()::DATE
     AND date < NOW()::DATE + INTERVAL '30 days'
   ORDER BY date;
   -- Verifikation: Feiertage korrekt in Tabelle?
   -- Pre-Flight-Check vor Feiertags-Wochenenden
   ```

---

## 5. Cross-Cutting Concerns

### 5.1 Monitoring & Alerting (Prometheus + Grafana)

**Metriken:**
```yaml
# DNC
dnc_check_coverage_ratio: COUNT(dncCheckTs IS NOT NULL) / COUNT(T(CallStart) IS NOT NULL)
opt_out_miss_rate: COUNT(outcome=OPT_OUT AND T(CallStart) NOT NULL) / COUNT(T(CallStart) NOT NULL)
opt_out_propagation_latency_seconds{quantile="0.95"}

# Disclosure
disclosure_coverage_ratio: COUNT(disclosureFlag=true) / COUNT(CONNECTED_*)
disclosure_miss_rate: COUNT(disclosureFlag!=true) / COUNT(CONNECTED_*)

# 48h
booking_48h_compliance_ratio: COUNT(T(Booking)>=leadIngestionTs+48h AND overrideFlag=false) / COUNT(overrideFlag=false)
booking_override_exception_rate: COUNT(overrideFlag=true) / COUNT(*)

# Business-Hours
calls_outside_business_hours_total: COUNT(calls außerhalb 08:00–18:00 oder Weekend)
```

**Alerts (PagerDuty):**
```yaml
- name: DNCAuditFailure
  condition: dnc_check_coverage_ratio < 1.0
  severity: P1
  action: Stopp aller Kampagnen + Root-Cause

- name: OptOutMissRateHigh
  condition: opt_out_miss_rate > 0.005 (0.5%)
  severity: P1
  action: Kampagnen-Stopp + Manual-Review

- name: DisclosureMissRateHigh
  condition: disclosure_miss_rate > 0.001 (0.1%)
  severity: P1
  action: Kampagnen-Stopp + Manual-Review (TCK-019)

- name: Booking48hComplianceLow
  condition: booking_48h_compliance_ratio < 0.98
  severity: P2
  action: Manual-Review + Bug-Fix

- name: CallsOutsideBusinessHours
  condition: calls_outside_business_hours_total > 0
  severity: P1
  action: Scheduler-Bug + sofortiger Fix
```

### 5.2 Audit-Trail (Event Store)

**Retention:** 13 Monate (CR-005 GDPR)

**Immutability:** Append-Only (kein UPDATE/DELETE)

**GDPR-Konformität:**
- Nach 13 Monaten: Anonymisierung (`phone_number` → SHA256-Hash, `transcript_summary` → NULL)
- Right to Access (Art. 15): API-Endpoint `/api/v1/audit/export?phone_number=+49...`
- Right to Erasure (Art. 17): Soft-Delete (`deleted_at` Flag), DNC-Eintrag entfernen (selten)

---

**END OF COMPLIANCE POLICIES**
