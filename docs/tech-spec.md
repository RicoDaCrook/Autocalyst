# Autocalyst – Technical Specification (v0.2 FINAL)

**Status:** FINAL
**Version:** v0.2
**Date:** 2025-10-18
**Sources:** `docs/brief.md`, `docs/prd.md v0.2 (FINAL)`, `docs/architecture.md v0.2 (FINAL)`
**Phase:** BMAD D-Phase (Design/Tech Spec)

**Changelog:**
- **v0.2 FINAL:** PRD/Arch-konforme Business-Hours (08:00–18:00), Retry-Timings (T+3–4h / T+48h), Outcome-Tokens exakt (keine Wildcards), Kalender-KPI-Events verpflichtend (T(IcsDelivered), T(EventCreated), T(EventAccepted)), handoverStatus-Flag (kein neues Outcome).

---

## 0. Referenzen & Leitplanken

### 0.1 Outcome-Tokens (EXACT, NO WILDCARDS)

**Strict adherence to PRD Event Schema v1:**

```
['CONNECTED_QUALIFIED_BOOKED', 'CONNECTED_DISQUALIFIED', 'CONNECTED_QUALIFIED_CALLBACK',
 'VOICEMAIL', 'NO_ANSWER', 'OPT_OUT', 'CALL_BACK_LATER', 'TECHNICAL_FAILURE']
```

**WICHTIG:** Keine Pattern-Matches, keine Wildcards (`CONNECTED_*`), keine neuen Tokens ohne PRD-Amendment.

### 0.2 Business-Hours & Retry-Timings

**Business-Hours (Lead-lokal):**
- Mo–Fr, 08:00–18:00 CET/CEST
- Keine Anrufe an Wochenenden (Sa/So)
- Keine Anrufe an Feiertagen (bundeslandspezifisch: PLZ→Bundesland, z. B. 80xxx→Bayern)

**Retry-Cadence (PRD-konform):**
- **Attempt 1 → 2:** T+3–4h (±15 min Jitter), innerhalb Business-Hours (08:00–18:00)
- **Attempt 2 → 3:** T+48h (±15 min Jitter), innerhalb Business-Hours (08:00–18:00)
- **Max Attempts:** 3 (danach STOP; Post-MVP: konfigurierbar)

**Business-Hours Gate:**
- Falls Retry außerhalb 08:00–18:00 oder Wochenende → Verschiebung auf nächsten Werktag 08:00
- Beispiel: Retry geplant für Samstag 10:00 → verschoben auf Montag 08:00 (±15 min Jitter)

### 0.3 KPI-Kalender-Events (Messbarkeit)

**Kritische Timestamps (Event Schema v1):**
- `T(Booking)` – Timestamp Terminbuchung (ICS-Generierung)
- `T(IcsDelivered)` – Timestamp ICS-Zustellung per E-Mail
- `T(EventCreated)` – Timestamp Kalendereintrag erstellt (Google/Outlook API)
- `T(EventAccepted)` – Timestamp ACCEPTED-Status vom Teilnehmer (binnen 24h)

**KPI-Anforderungen:**
- **Kalender-Buchungserfolg:** `COUNT(T(EventCreated) IS NOT NULL) / COUNT(CONNECTED_QUALIFIED_BOOKED) ≥ 95 %`
- **Kalender-Annahme:** `COUNT(T(EventAccepted) IS NOT NULL binnen 24h) / COUNT(T(EventCreated)) ≥ 85 %`

**CSV-Fallback-Bedingung (ADR-005):**
- CSV-Fallback NUR zulässig, wenn `T(IcsDelivered)`, `T(EventCreated)`, `T(EventAccepted)` weiterhin erfasst werden.
- Falls nicht erfassbar → CSV-Fallback = Post-MVP (um KPI-Verwässerung zu vermeiden).

### 0.4 Handover-Modell (ADR-006)

**Kein neues Outcome-Token:**
- Handover wird via `handoverStatus` Flag getrackt (nicht als separates Outcome).
- `handoverStatus`: `'NONE'` | `'REQUESTED'` | `'HANDOVER_ACCEPTED'` | `'FAILED'`
- `handoverTs`: Timestamp des Handover-Requests

**Outcome bei Handover:**
- Bei erfolgreicher Handover: `outcome='CONNECTED_QUALIFIED_CALLBACK'`, `handoverStatus='HANDOVER_ACCEPTED'`
- Bei fehlgeschlagener Handover: `outcome='CONNECTED_QUALIFIED_CALLBACK'`, `handoverStatus='FAILED'`

---

## 1. Komponenten-Spezifikation (API & Verträge)

### 1.1 Campaign Scheduler

**Responsibility:** Load leads from CSV/API; schedule outbound calls per business-hours clock; enforce retry cadence.

**API Endpoints (REST):**

```
POST /api/v1/campaigns/{campaign_id}/leads/upload
Request:
{
  "tenant_id": "uuid",
  "campaign_id": "uuid",
  "file_url": "s3://bucket/leads.csv",
  "field_mapping": {
    "phone_number": "column_phone",
    "first_name": "column_fname",
    "last_name": "column_lname",
    "company": "column_company",
    "postal_code": "column_plz"
  }
}
Response (202 Accepted):
{
  "upload_id": "uuid",
  "status": "processing",
  "estimated_completion": "ISO8601"
}

GET /api/v1/campaigns/{campaign_id}/leads/upload/{upload_id}/status
Response:
{
  "upload_id": "uuid",
  "status": "completed",
  "leads_total": 2000,
  "leads_valid": 1950,
  "leads_duplicates": 30,
  "leads_dnc_blocked": 20,
  "errors": []
}

POST /api/v1/campaigns/{campaign_id}/schedule_retry
Request:
{
  "lead_id": "uuid",
  "attempt": 2,
  "scheduled_time": "ISO8601"  // Muss innerhalb Business-Hours 08:00–18:00 liegen
}
Response (200 OK):
{
  "retry_id": "uuid",
  "scheduled_time": "ISO8601",  // Ggf. angepasst (Business-Hours Gate)
  "business_hours_adjusted": true
}
```

**Zeitbudgets:**
- CSV Upload Processing: < 60 sec für 10k Zeilen (P95)
- Schedule Retry API: < 200 ms (P95)

**Fehlercodes:**
- `400` – Invalid field mapping, CSV format error
- `409` – Campaign already processing
- `422` – Business-hours violation (scheduled_time außerhalb 08:00–18:00 Mon–Fri)

**Idempotency:**
- `Idempotency-Key` Header für `/schedule_retry` (verhindert Doppel-Scheduling bei Retry)

**Emitted Events:**
- `LEAD_INGESTED` → Event Store
- `RETRY_SCHEDULED` → Event Store

---

### 1.2 Lead Queue Manager

**Responsibility:** Maintains call queue; dequeues next lead; checks DNC status; enforces 3-attempt limit.

**API Endpoints (gRPC):**

```protobuf
service LeadQueueService {
  rpc EnqueueLead(EnqueueLeadRequest) returns (EnqueueLeadResponse);
  rpc DequeueLead(DequeueLeadRequest) returns (DequeueLeadResponse);
  rpc CheckDNC(CheckDNCRequest) returns (CheckDNCResponse);
}

message EnqueueLeadRequest {
  string tenant_id = 1;
  string lead_id = 2;
  int32 attempt = 3;  // 1, 2, or 3
  google.protobuf.Timestamp scheduled_time = 4;
}

message EnqueueLeadResponse {
  string queue_id = 1;
  bool enqueued = 2;
  string reason = 3;  // e.g., "DNC_BLOCKED", "MAX_ATTEMPTS_REACHED"
}

message DequeueLeadRequest {
  string tenant_id = 1;
}

message DequeueLeadResponse {
  string lead_id = 1;
  string phone_number = 2;
  int32 attempt = 3;
  google.protobuf.Timestamp dnc_check_ts = 4;
}

message CheckDNCRequest {
  string phone_number = 1;
  string tenant_id = 2;
}

message CheckDNCResponse {
  bool is_opted_out = 1;
  google.protobuf.Timestamp opted_out_at = 2;
}
```

**Zeitbudgets:**
- `EnqueueLead`: < 100 ms (P95)
- `DequeueLead`: < 50 ms (P95)
- `CheckDNC`: < 20 ms (P95) – Redis cache hit

**Fehlercodes (gRPC Status):**
- `INVALID_ARGUMENT` – Invalid attempt number (not 1/2/3)
- `FAILED_PRECONDITION` – Lead on DNC list
- `RESOURCE_EXHAUSTED` – Queue full (rate limit)

**Consumed Events:**
- `OPT_OUT` → DNC List Manager (updates DNC cache)

**Emitted Events:**
- `LEAD_DEQUEUED` → Event Store

---

### 1.3 Orchestrator Engine

**Responsibility:** Real-time call state machine; routes audio ↔ STT/TTS/LLM; executes conversation script; emits outcome events.

**API Endpoints (WebSocket + REST):**

```
WebSocket: ws://orchestrator.autocalyst.local/v1/call/{call_id}
- Bidirectional audio stream (RTP/WebRTC)
- STT → LLM → TTS pipeline

POST /api/v1/orchestrator/initiate_call
Request:
{
  "lead_id": "uuid",
  "phone_number": "E.164",
  "attempt": 1,
  "tenant_id": "uuid"
}
Response (200 OK):
{
  "call_id": "uuid",
  "status": "initiated",
  "websocket_url": "ws://..."
}

POST /api/v1/orchestrator/emit_outcome
Request:
{
  "call_id": "uuid",
  "outcome": "CONNECTED_QUALIFIED_BOOKED",  // EXACT token from §0.1
  "appointment_id": "uuid",
  "slot": "ISO8601",
  "handover_status": "NONE"  // or REQUESTED/HANDOVER_ACCEPTED/FAILED
}
Response (200 OK):
{
  "event_id": "uuid"
}
```

**Zeitbudgets (NFR-002):**
- Orchestrator Decision Latency: **P50 < 1s, P95 < 1.5s, P99 < 2.5s**
  (gemessen: `T(STT-Final) → T(LLM-Response-Start)`)

**Fehlercodes:**
- `400` – Invalid outcome token (not in §0.1 list)
- `408` – LLM timeout (> 2.5s P99)
- `503` – STT/TTS service unavailable

**Idempotency:**
- `emit_outcome` mit `Idempotency-Key` (verhindert Doppel-Logging bei Retry)

**Emitted Events:**
- `CALL_INITIATED`, `CALL_CONNECTED`, `CALL_OUTCOME`, `WARM_HANDOVER`

---

### 1.4 Conversation AI (LLM)

**Responsibility:** Qualifies lead via script; proposes appointment slot(s); handles objections; detects opt-out.

**API Endpoints (REST):**

```
POST /api/v1/llm/qualify_lead
Request:
{
  "call_id": "uuid",
  "transcript": "string",
  "script_step": "intro | pain_points | slot_proposal | objection_handling",
  "tenant_id": "uuid"
}
Response (200 OK):
{
  "response": "string",
  "qualification_result": "QUALIFIED | DISQUALIFIED | CALLBACK",
  "confidence": 0.85,
  "kb_source": "FAQ_Solar.pdf, Seite 5"  // Zitierpflicht
}

POST /api/v1/llm/detect_opt_out
Request:
{
  "transcript": "Bitte nie wieder anrufen!"
}
Response (200 OK):
{
  "opt_out_detected": true,
  "confidence": 0.95
}

POST /api/v1/llm/propose_slots
Request:
{
  "available_slots": ["ISO8601_1", "ISO8601_2"],
  "lead_preferences": "morgens bevorzugt"
}
Response (200 OK):
{
  "response": "Passt Ihnen Dienstag 10 Uhr oder 14 Uhr besser?",
  "slot_ranking": [1, 2]
}
```

**Zeitbudgets:**
- `qualify_lead`: < 1s (P50), < 1.5s (P95) – Teil von NFR-002
- `detect_opt_out`: < 200 ms (P95)

**Fehlercodes:**
- `400` – Invalid script_step
- `424` – KB query failed (no source found)

**Consumed Events:** None (stateless)

**Emitted Events:** None (Orchestrator emittiert)

---

### 1.5 STT/TTS Service

**Responsibility:** Speech ↔ text; low latency; German language.

**API Endpoints (Streaming):**

```
WebSocket: ws://stt.autocalyst.local/v1/transcribe/{call_id}
- Input: Audio chunks (16kHz, mono, PCM)
- Output: Transcript events (partial + final)

POST /api/v1/tts/synthesize
Request:
{
  "text": "Guten Tag, hier spricht ein KI-Assistent...",
  "voice_id": "de-DE-neural-1",
  "tenant_id": "uuid"
}
Response (200 OK):
{
  "audio_url": "s3://bucket/audio.mp3",
  "duration_ms": 3500
}
```

**Zeitbudgets (NFR-001):**
- STT Latency: **P95 < 500ms, P99 < 700ms**
  (gemessen: `T(Audio-Chunk received) → T(Transcript emitted)`)
- TTS Synthesis: < 300 ms (P95)

**Provider-Strategie (ADR-002):**
- Primary: Deepgram (low latency)
- Fallback: Google Speech-to-Text (if Deepgram P95 > 500ms for >5 min)

**Fehlercodes:**
- `400` – Unsupported audio format
- `503` – Provider unavailable (triggers failover)

---

### 1.6 Telephony Gateway

**Responsibility:** SIP/WebRTC trunk; dial DE numbers; manage call legs.

**API Endpoints (REST):**

```
POST /api/v1/telephony/dial
Request:
{
  "phone_number": "E.164",
  "caller_id": "+4930...",
  "tenant_id": "uuid"
}
Response (200 OK):
{
  "call_sid": "uuid",
  "status": "ringing | answered | no_answer | voicemail"
}

POST /api/v1/telephony/bridge
Request:
{
  "customer_call_sid": "uuid",
  "dealer_phone": "E.164"
}
Response (200 OK):
{
  "bridge_sid": "uuid",
  "status": "bridged"
}
```

**Provider-Strategie (ADR-001):**
- Primary: Twilio (90% traffic)
- Fallback: Vonage (10% + failover)
- Circuit Breaker: 3 consecutive failures → switch provider

**Zeitbudgets:**
- Dial Latency: < 5s (P95) – bis call_answered/no_answer
- Bridge Latency: < 2s (P95)

**Fehlercodes:**
- `400` – Invalid phone number format
- `429` – Rate limit exceeded
- `503` – Provider unavailable (triggers failover)

---

### 1.7 DNC List Manager

**Responsibility:** Store opted-out phone numbers; propagate opt-out <5 min P95.

**API Endpoints (REST):**

```
POST /api/v1/dnc/add
Request:
{
  "phone_number": "E.164",
  "tenant_id": "uuid",
  "source": "CALL | MANUAL | IMPORT",
  "reason": "Lead requested opt-out during call"
}
Response (200 OK):
{
  "opted_out_at": "ISO8601",
  "dnc_update_confirmed_ts": "ISO8601"  // Cache invalidated
}

GET /api/v1/dnc/check/{phone_number}?tenant_id={tenant_id}
Response (200 OK):
{
  "is_opted_out": true,
  "opted_out_at": "ISO8601"
}
```

**Zeitbudgets (NFR-004):**
- Opt-Out Propagation: **P95 < 5 min**
  (gemessen: `T(optOutTs) → T(dncUpdateConfirmedTs)`)
- DNC Check: < 20 ms (P95) – Redis cache hit

**Implementation:**
- **In-Memory Cache:** Redis (TTL < 5 min)
- **Persistent DB:** PostgreSQL `dnc_list` table
- **Cache Invalidation:** On new opt-out → broadcast to all Lead Queue Manager instances (Pub/Sub)

**Fehlercodes:**
- `409` – Phone number already on DNC list

---

### 1.8 Calendar Integration

**Responsibility:** Query dealer calendar; propose slots ≥48h future; book confirmed appointments.

**API Endpoints (REST):**

```
POST /api/v1/calendar/get_available_slots
Request:
{
  "dealer_id": "uuid",
  "min_lead_time_hours": 48,
  "slot_count": 2,
  "start_date": "ISO8601",
  "end_date": "ISO8601"
}
Response (200 OK):
{
  "slots": [
    {"slot_id": "uuid", "start_time": "ISO8601", "duration_min": 60},
    {"slot_id": "uuid", "start_time": "ISO8601", "duration_min": 60}
  ]
}

POST /api/v1/calendar/book_appointment
Request:
{
  "dealer_id": "uuid",
  "lead_id": "uuid",
  "slot_id": "uuid",
  "override_flag": false,
  "consent_documented": false
}
Response (200 OK):
{
  "appointment_id": "uuid",
  "T_Booking": "ISO8601",
  "T_EventCreated": "ISO8601",
  "T_IcsDelivered": "ISO8601"
}
```

**Zeitbudgets:**
- `get_available_slots`: < 500 ms (P95)
- `book_appointment`: < 1s (P95)
- **Event Creation:** `T(EventCreated)` MUSS binnen 30 sec nach `T(Booking)` gesetzt sein (FR-010)

**Provider-Integrationen:**
- Google Calendar (OAuth2)
- Microsoft Outlook (OAuth2)
- Calendly (API Key) – Post-MVP

**Fehlercodes:**
- `400` – Invalid slot_id (not ≥48h)
- `409` – Slot already booked (conflict)
- `503` – Calendar API unavailable (fallback: ICS per E-Mail)

**Emitted Events:**
- `APPOINTMENT_BOOKED` → Event Store (mit `T(Booking)`, `T(EventCreated)`, `T(IcsDelivered)`)

---

### 1.9 Event Store

**Responsibility:** Immutable append-only log; store all events (Event Schema v1); retention 13 months.

**API Endpoints (REST):**

```
POST /api/v1/events/emit
Request:
{
  "event_type": "CALL_OUTCOME",
  "tenant_id": "uuid",
  "lead_id": "uuid",
  "outcome": "CONNECTED_QUALIFIED_BOOKED",  // EXACT token from §0.1
  "attempt": 1,
  "T_CallStart": "ISO8601",
  "T_FirstConnected": "ISO8601",
  "T_Booking": "ISO8601",
  "T_IcsDelivered": "ISO8601",
  "T_EventCreated": "ISO8601",
  "T_EventAccepted": "ISO8601",
  "disclosure_flag": true,
  "dnc_check_ts": "ISO8601",
  "handover_status": "NONE",
  "handover_ts": null
}
Response (201 Created):
{
  "event_id": "uuid",
  "timestamp": "ISO8601"
}

GET /api/v1/events/query
Request (Query Params):
{
  "tenant_id": "uuid",
  "start_date": "ISO8601",
  "end_date": "ISO8601",
  "outcome": "CONNECTED_QUALIFIED_BOOKED"  // Optional filter
}
Response (200 OK):
{
  "events": [/* Event Schema v1 objects */],
  "total": 1234
}
```

**Zeitbudgets:**
- Emit Event: < 100 ms (P95)
- Query Events: < 2s (P95) – für Dashboard-Queries

**Retention Policy (NFR-006):**
- 13 Monate (GDPR compliance)
- Danach: Anonymisierung (PII → Hash) oder Soft-Delete (`deleted_at` flag)

**Fehlercodes:**
- `400` – Invalid outcome token (not in §0.1 list)
- `422` – Missing required field (`disclosure_flag`, `dnc_check_ts`)

---

## 2. Sequenz-Spezifikation (3 Kernflows, PRODUKTIONSREIF)

### 2.1 Outbound → Qualify → Slots → Booking ≥48h

**Topics/Queues (Message Broker: Kafka/RabbitMQ):**
- `lead.ingested` → Campaign Scheduler → Lead Queue Manager
- `lead.dequeued` → Lead Queue Manager → Orchestrator Engine
- `call.outcome` → Orchestrator Engine → Event Store

**Sequence (mit Timeouts & Retries):**

```
1. Campaign Scheduler → Lead Queue Manager: PublishMessage(topic="lead.ingested", payload={lead_id, attempt=1, scheduled_time})
   - Timeout: 5s
   - Retry: 3x (exponential backoff 1s, 2s, 4s)

2. Lead Queue Manager → DNC List Manager: gRPC CheckDNC(phone_number)
   - Timeout: 50ms
   - Retry: 2x (circuit breaker if >3 failures)
   - Fallback: Assume NOT opted-out (alert + manual review)

3. Lead Queue Manager → Orchestrator Engine: gRPC InitiateCall(lead_id, phone_number, attempt=1)
   - Timeout: 10s
   - No Retry (call attempt counted)

4. Orchestrator Engine → Event Store: REST POST /api/v1/events/emit (event_type="CALL_INITIATED")
   - Timeout: 200ms
   - Retry: 3x (idempotent via Idempotency-Key)

5. Orchestrator Engine → Telephony Gateway: REST POST /api/v1/telephony/dial
   - Timeout: 30s (ring timeout)
   - No Retry (call already initiated)

6. Telephony Gateway → Orchestrator Engine: WebSocket call_answered event
   - Timeout: 30s (no answer → outcome='NO_ANSWER')

7. Orchestrator Engine → Event Store: REST POST /api/v1/events/emit (event_type="CALL_CONNECTED")
   - Timeout: 200ms
   - Retry: 3x

8. Orchestrator Engine → TTS Service: REST POST /api/v1/tts/synthesize (text="Dies ist ein automatisierter Anruf...")
   - Timeout: 500ms
   - Retry: 2x (fallback: pregenerated audio cache)

9. Orchestrator Engine → STT Service: WebSocket transcribe (audio stream)
   - Timeout per chunk: 700ms (P99 SLO)
   - No Retry (real-time stream)

10. Orchestrator Engine → Conversation AI: REST POST /api/v1/llm/qualify_lead (script_step="intro")
    - Timeout: 2.5s (P99 SLO)
    - Retry: 1x (if timeout, fallback to Warm-Handover)

11. [Repeat steps 9–10 for Prio 1–3 pain points per script]

12. Conversation AI → Orchestrator Engine: qualification_result="QUALIFIED"

13. Orchestrator Engine → Calendar Integration: REST POST /api/v1/calendar/get_available_slots (min_lead_time_hours=48)
    - Timeout: 1s
    - Retry: 2x
    - Fallback: If API down, outcome='CONNECTED_QUALIFIED_CALLBACK' (manual scheduling)

14. Calendar Integration → Orchestrator Engine: slots=[slot1_≥48h, slot2_≥48h]

15. Orchestrator Engine → Conversation AI: REST POST /api/v1/llm/propose_slots
    - Timeout: 1.5s
    - Retry: 1x

16. Conversation AI → Orchestrator Engine: response="Passt Ihnen Dienstag 10 Uhr oder 14 Uhr besser?"

17. [STT → LLM → TTS cycle for slot confirmation]

18. Orchestrator Engine → Calendar Integration: REST POST /api/v1/calendar/book_appointment (slot_id, override_flag=false)
    - Timeout: 2s
    - Retry: 2x (idempotent via slot_id)
    - Fallback: If booking fails → outcome='CONNECTED_QUALIFIED_CALLBACK'

19. Calendar Integration → Orchestrator Engine: {appointment_id, T_Booking, T_EventCreated, T_IcsDelivered}

20. Orchestrator Engine → Event Store: REST POST /api/v1/events/emit (outcome='CONNECTED_QUALIFIED_BOOKED')
    - Timeout: 200ms
    - Retry: 3x

21. Orchestrator Engine → Telephony Gateway: REST POST /api/v1/telephony/hangup
    - Timeout: 2s
    - No Retry (best-effort)
```

**Business-Hours Gate (Step 1):**
- `scheduled_time` MUSS innerhalb 08:00–18:00 Mon–Fri liegen (Lead-Zeitzone CET/CEST)
- Falls außerhalb → Campaign Scheduler verschiebt auf nächsten Werktag 08:00 (±15 min Jitter)

**48h Lead-Time Enforcement (Step 13):**
- `min_lead_time_hours=48` → nur Slots ≥48h werden zurückgegeben
- Ausnahme: Falls `override_flag=true AND consent_documented=true` → <48h erlaubt (max 2% aller Bookings)

---

### 2.2 Retry Flow (Attempt 1→2→3 mit Business-Hours Gate)

**Sequence:**

```
--- Attempt 1 (immediate) ---
1. Campaign Scheduler → Lead Queue Manager: PublishMessage(topic="lead.ingested", payload={lead_id, attempt=1, scheduled_time=now})

2. [Outbound call flow as per §2.1]

3. Orchestrator Engine → Event Store: emit(outcome='NO_ANSWER', attempt=1)

4. Orchestrator Engine → Lead Queue Manager: gRPC CallFailed(lead_id, outcome='NO_ANSWER', attempt=1)
   - Timeout: 1s
   - Retry: 2x

--- Retry Logic (Attempt 1 → 2) ---
5. Lead Queue Manager: check_retry_policy(attempt=1)
   - Policy: Attempt 1 → 2: T+3–4h (±15 min Jitter), innerhalb Business-Hours 08:00–18:00
   - Jitter: random(180–240 min) ± random(0–15 min)

6. Lead Queue Manager → Campaign Scheduler: gRPC ScheduleRetry(lead_id, attempt=2, scheduled_time=T+3.5h)
   - Business-Hours Gate:
     - IF scheduled_time.hour NOT IN [8–18] OR scheduled_time.day_of_week IN [Sat, Sun] OR is_holiday(scheduled_time, lead_plz):
       → scheduled_time = next_business_day(08:00) ± jitter(15 min)

--- Attempt 2 (T+3–4h later, Business-Hours adjusted) ---
7. Campaign Scheduler → Lead Queue Manager: PublishMessage(topic="lead.ingested", payload={lead_id, attempt=2, scheduled_time=T+3.5h_adjusted})

8. [Outbound call flow as per §2.1]

9. Orchestrator Engine → Event Store: emit(outcome='VOICEMAIL', attempt=2)

10. Orchestrator Engine → Lead Queue Manager: gRPC CallFailed(lead_id, outcome='VOICEMAIL', attempt=2)

--- Retry Logic (Attempt 2 → 3) ---
11. Lead Queue Manager: check_retry_policy(attempt=2)
    - Policy: Attempt 2 → 3: T+48h (±15 min Jitter), innerhalb Business-Hours 08:00–18:00
    - Jitter: T + 48h ± random(0–15 min)

12. Lead Queue Manager → Campaign Scheduler: gRPC ScheduleRetry(lead_id, attempt=3, scheduled_time=T+48h)
    - Business-Hours Gate (same as step 6)

--- Attempt 3 (T+48h later from Attempt 2) ---
13. Campaign Scheduler → Lead Queue Manager: PublishMessage(topic="lead.ingested", payload={lead_id, attempt=3, scheduled_time=T+48h_adjusted})

14. [Outbound call flow as per §2.1]

15. Orchestrator Engine → Event Store: emit(outcome='CONNECTED_QUALIFIED_BOOKED', attempt=3)

--- Final State ---
16. Lead Queue Manager: mark_lead_completed(lead_id, final_outcome='CONNECTED_QUALIFIED_BOOKED')
    - State: COMPLETED
    - No further retries
```

**Business-Hours Gate Implementation (Pseudocode):**

```python
def apply_business_hours_gate(scheduled_time, lead_plz):
    """
    Enforces 08:00–18:00 Mon–Fri (Lead-Zeitzone CET/CEST).
    Verschiebt außerhalb auf nächsten Werktag 08:00 ±15 min Jitter.
    """
    lead_tz = get_timezone_from_plz(lead_plz)  # CET/CEST
    local_time = scheduled_time.astimezone(lead_tz)

    # Check Business-Hours (08:00–18:00 Mon–Fri)
    if local_time.hour < 8 or local_time.hour >= 18:
        # Zu früh → gleicher Tag 08:00, zu spät → nächster Tag 08:00
        if local_time.hour < 8:
            adjusted = local_time.replace(hour=8, minute=0)
        else:
            adjusted = (local_time + timedelta(days=1)).replace(hour=8, minute=0)
    else:
        adjusted = local_time

    # Check Wochenende
    if adjusted.weekday() in [5, 6]:  # Sat, Sun
        days_to_monday = (7 - adjusted.weekday()) % 7
        adjusted = adjusted + timedelta(days=days_to_monday)
        adjusted = adjusted.replace(hour=8, minute=0)

    # Check Feiertage (Bundesland aus PLZ)
    bundesland = get_bundesland_from_plz(lead_plz)  # e.g., 80xxx → Bayern
    while is_holiday(adjusted.date(), bundesland):
        adjusted = adjusted + timedelta(days=1)
        adjusted = adjusted.replace(hour=8, minute=0)

    # Apply Jitter (±15 min)
    jitter_min = random.randint(-15, 15)
    adjusted = adjusted + timedelta(minutes=jitter_min)

    return adjusted.astimezone(timezone.utc)  # Return UTC for DB storage
```

**Max Attempts Enforcement:**
- Nach Attempt 3 (egal welches Outcome): `mark_lead_completed(lead_id)`
- State: `COMPLETED` (keine weiteren Retries)
- Event: `MAX_ATTEMPTS_REACHED` (falls outcome != 'CONNECTED_QUALIFIED_BOOKED')

---

### 2.3 Warm-Handover (handoverStatus Flag; kein neues Outcome)

**Trigger:** Orchestrator-Unsicherheit (Confidence < 0.6) ODER Lead-Wunsch ("Ich möchte mit einem Menschen sprechen")

**Sequence:**

```
--- Pre-conditions: Lead qualifiziert, Dealer verfügbar für Handover ---

1. Conversation AI → Orchestrator Engine: REST POST /api/v1/llm/qualify_lead
   - Response: {qualification_result="QUALIFIED", confidence=0.55}
   - Threshold Check: IF confidence < 0.6 → trigger Warm-Handover

2. Orchestrator Engine → Calendar Integration: REST GET /api/v1/calendar/is_dealer_available_now?dealer_id={dealer_id}
   - Timeout: 500ms
   - Response: {available=true, dealer_phone="+4930..."}

3. Orchestrator Engine → TTS Service: synthesize("Einen Moment bitte, ich verbinde Sie mit unserem Berater.")

4. Orchestrator Engine → Telephony Gateway: REST POST /api/v1/telephony/hold_customer (call_sid)

5. Orchestrator Engine → Telephony Gateway: REST POST /api/v1/telephony/dial (phone_number=dealer_phone)
   - Timeout: 30s

6. Telephony Gateway → Orchestrator Engine: dealer_answered

7. Orchestrator Engine → Telephony Gateway: REST POST /api/v1/telephony/brief_dealer
   - Context: {lead_summary="Qualified lead, Prio 1+2+3 confirmed", lead_id, phone_number}

8. Orchestrator Engine → Telephony Gateway: REST POST /api/v1/telephony/bridge (customer_call_sid, dealer_call_sid)
   - Timeout: 5s

9. Orchestrator Engine → Event Store: emit(event_type="WARM_HANDOVER", dealer_id, handover_ts=now)

10. Telephony Gateway → Orchestrator Engine: call_ended (either party hangs up)

11. Orchestrator Engine → Event Store: emit(outcome='CONNECTED_QUALIFIED_CALLBACK', handover_status='HANDOVER_ACCEPTED', duration, dealer_id)
    - **KEIN** neues Outcome-Token (ADR-006)
    - handover_status: 'HANDOVER_ACCEPTED' (falls Dealer call_answered)
    - handover_status: 'FAILED' (falls Dealer no_answer oder timeout)

12. Orchestrator Engine: cleanup()
```

**handoverStatus Enum:**
- `'NONE'` – Kein Handover (Standard)
- `'REQUESTED'` – Handover angefordert (Dealer wird kontaktiert)
- `'HANDOVER_ACCEPTED'` – Dealer hat Call angenommen + Lead übernommen
- `'FAILED'` – Dealer nicht erreichbar oder Handover abgelehnt

**SLA Tracking (NFR-004):**
- Warm-Handover-SLA: **P90 ≤ 10 Min** (Business-Hours Mo–Fr 08:00–18:00 CET)
- Gemessen: `T(Handover-Request) → T(Human-Contact)` (nur Business-Hours)
- Falls außerhalb Business-Hours (z. B. Freitag 18:30) → NICHT in SLA-Berechnung einbezogen

**Fallback:**
- Falls `is_dealer_available_now=false` → outcome='CONNECTED_QUALIFIED_CALLBACK' (ohne Handover), handover_status='FAILED'
- Notification an SDR/BDR Dashboard: "Handover request failed (dealer unavailable)"

---

## 3. Datenbank-Schema (SQL DDL Entwurf)

### 3.1 Table: events

**Purpose:** Immutable append-only log (Event Schema v1); retention 13 months.

```sql
CREATE TABLE events (
  event_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  tenant_id UUID NOT NULL,
  lead_id UUID NOT NULL,
  campaign_id UUID,
  phone_number VARCHAR(20),  -- E.164 format
  attempt_number INT CHECK (attempt_number IN (1, 2, 3)),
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

  -- Handover Fields (ADR-006)
  handover_status VARCHAR(20) CHECK (handover_status IN ('NONE', 'REQUESTED', 'HANDOVER_ACCEPTED', 'FAILED')) DEFAULT 'NONE',
  handover_ts TIMESTAMPTZ,

  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  deleted_at TIMESTAMPTZ  -- Soft-delete (GDPR Art. 17)
);

-- Indexes
CREATE INDEX idx_events_tenant_id ON events(tenant_id);
CREATE INDEX idx_events_lead_id ON events(lead_id);
CREATE INDEX idx_events_timestamp ON events(timestamp DESC);
CREATE INDEX idx_events_outcome ON events(outcome);
CREATE INDEX idx_events_T_Booking ON events(T_Booking) WHERE T_Booking IS NOT NULL;

-- Row-Level Security (RLS) Policy (NFR-007)
ALTER TABLE events ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_events ON events
  USING (tenant_id = current_setting('app.current_tenant_id')::UUID);

-- Retention Policy (13 Monate)
-- Cron Job: SELECT * FROM events WHERE created_at < NOW() - INTERVAL '13 months' → Anonymize or Soft-Delete
```

---

### 3.2 Table: leads

**Purpose:** Lead metadata & state machine.

```sql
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
CREATE UNIQUE INDEX idx_leads_tenant_phone_company ON leads(tenant_id, phone_number, company);  -- Dedupe

-- Row-Level Security (RLS)
ALTER TABLE leads ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_leads ON leads
  USING (tenant_id = current_setting('app.current_tenant_id')::UUID);
```

---

### 3.3 Table: dnc_list

**Purpose:** Do-Not-Call list; opt-out tracking.

```sql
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
  USING (tenant_id = current_setting('app.current_tenant_id')::UUID);
```

**Cache Strategy:**
- Redis: `dnc:{tenant_id}:{phone_number}` → TTL 5 min
- On INSERT → invalidate Redis cache + broadcast to all Lead Queue Manager instances (Pub/Sub)

---

### 3.4 Table: handovers

**Purpose:** Warm-Handover tracking (separate from events for operational queries).

```sql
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
  USING (tenant_id = current_setting('app.current_tenant_id')::UUID);
```

---

### 3.5 Table: calendars

**Purpose:** Dealer calendar metadata & slot availability cache.

```sql
CREATE TABLE calendars (
  calendar_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id UUID NOT NULL,
  dealer_id UUID NOT NULL,
  provider VARCHAR(20) CHECK (provider IN ('GOOGLE', 'MICROSOFT', 'CALENDLY')) DEFAULT 'GOOGLE',

  oauth_access_token_encrypted TEXT,  -- AES-256 encrypted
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
  USING (tenant_id = current_setting('app.current_tenant_id')::UUID);
```

**Encryption at Rest (NFR-005):**
- `oauth_access_token_encrypted`, `oauth_refresh_token_encrypted` → AES-256 (DB-level encryption via AWS RDS/Azure SQL)
- Secrets rotation: 90 days (OAuth refresh tokens rotated automatically)

---

## 4. Telephony/Provider-Routing

### 4.1 Multi-Provider Strategy (ADR-001)

**Providers:**
- **Primary:** Twilio (90% traffic)
- **Fallback:** Vonage (10% + failover)

**Routing Logic:**

```python
def route_call(phone_number, tenant_id):
    """
    Routes 90% to Twilio, 10% to Vonage for testing.
    Failover to Vonage if Twilio circuit breaker open.
    """
    # Circuit Breaker Check
    if circuit_breaker.is_open('twilio'):
        provider = 'vonage'
    elif random.random() < 0.9:
        provider = 'twilio'
    else:
        provider = 'vonage'

    try:
        response = dial_via_provider(provider, phone_number, tenant_id)
        circuit_breaker.record_success(provider)
        return response
    except ProviderException as e:
        circuit_breaker.record_failure(provider)

        # Failover
        if provider == 'twilio' and not circuit_breaker.is_open('vonage'):
            return dial_via_provider('vonage', phone_number, tenant_id)
        else:
            raise
```

**Circuit Breaker Config:**
- **Failure Threshold:** 3 consecutive failures
- **Timeout:** 60 seconds (circuit open)
- **Half-Open State:** 1 success → circuit closed

**Health Probes:**
- Twilio: `GET https://status.twilio.com/api/v2/status.json` (every 30s)
- Vonage: `GET https://status.nexmo.com/api/v2/status.json` (every 30s)
- Alert if both providers unavailable

---

### 4.2 HLR/Carrier Lookup (ADR-007)

**Purpose:** Validate DE phone numbers, detect mobile/landline, check reachability.

**Provider:** Twilio Lookup API

**Usage:**

```python
def validate_phone_number(phone_number):
    """
    Pre-validation via Twilio Lookup API.
    Cost: €0.005/lookup (skip reachability check for MVP).
    """
    try:
        lookup_response = twilio_client.lookups.phone_numbers(phone_number).fetch(
            type=['carrier'],  # mobile/landline detection
            country_code='DE'
        )

        return {
            'valid': True,
            'carrier_type': lookup_response.carrier['type'],  # mobile | landline
            'carrier_name': lookup_response.carrier['name']
        }
    except TwilioException as e:
        if e.status == 404:
            return {'valid': False, 'reason': 'PREVALIDATION_INVALID'}
        else:
            # Fallback: libphonenumber (open-source)
            return validate_via_libphonenumber(phone_number)
```

**Cost Wächter:**
- Max Lookups/Month: 10k (MVP)
- Alert if >8k used (80% threshold)

**Fallback (Budget-Constrained):**
- libphonenumber (open-source) for basic validation (no carrier detection)

---

## 5. Observability

### 5.1 Metriken → KPIs Mapping

**Prometheus Metrics:**

```
# Campaign Scheduler
autocalyst_leads_ingested_total{tenant_id, campaign_id}
autocalyst_leads_dnc_blocked_total{tenant_id}

# Orchestrator Engine
autocalyst_calls_initiated_total{tenant_id, attempt}
autocalyst_calls_connected_total{tenant_id, outcome}
autocalyst_orchestrator_latency_seconds{quantile, tenant_id}  # P50, P95, P99

# STT/TTS Service
autocalyst_stt_latency_seconds{quantile, provider}  # P95, P99
autocalyst_tts_latency_seconds{quantile, provider}

# DNC List Manager
autocalyst_dnc_check_latency_seconds{quantile}
autocalyst_opt_out_propagation_latency_seconds{quantile}  # P95

# Calendar Integration
autocalyst_calendar_api_latency_seconds{quantile, provider}
autocalyst_appointments_booked_total{tenant_id, override_flag}

# Event Store
autocalyst_events_emitted_total{tenant_id, event_type}
```

**KPI Queries (PromQL):**

```
# 48h-Kontaktquote (Guardrail 1)
(
  sum(autocalyst_calls_connected_total{outcome=~"CONNECTED_QUALIFIED_BOOKED|CONNECTED_DISQUALIFIED|CONNECTED_QUALIFIED_CALLBACK"})
  /
  sum(autocalyst_leads_ingested_total)
) * 100

# No-Show-Rate (Guardrail 2)
(
  sum(events{outcome="CONNECTED_QUALIFIED_BOOKED", meeting_status="NO_SHOW"})
  /
  sum(events{outcome="CONNECTED_QUALIFIED_BOOKED", T_EventCreated != null})
) * 100

# Cost-per-Meeting (Guardrail 3)
(
  sum(costs_total{category=~"dial|llm|tts|stt|telephony"})
  /
  sum(events{outcome="CONNECTED_QUALIFIED_BOOKED"})
)

# Opt-Out-Fehlgriffe (Guardrail 4)
(
  sum(autocalyst_calls_initiated_total{lead_in_dnc=true})
  /
  sum(autocalyst_calls_initiated_total)
) * 100
```

---

### 5.2 Logs/Traces

**Structured Logging (JSON):**

```json
{
  "timestamp": "2025-10-18T14:32:01Z",
  "level": "INFO",
  "service": "orchestrator-engine",
  "trace_id": "uuid",
  "span_id": "uuid",
  "tenant_id": "uuid",
  "lead_id": "uuid",
  "call_id": "uuid",
  "message": "Call outcome emitted",
  "outcome": "CONNECTED_QUALIFIED_BOOKED",
  "T_CallStart": "2025-10-18T14:30:00Z",
  "T_Booking": "2025-10-18T14:32:00Z"
}
```

**Distributed Tracing (Jaeger/Zipkin):**
- Trace: `lead_ingestion → call_initiation → stt → llm → tts → calendar_booking → outcome_emit`
- Spans: Each API call (Campaign Scheduler → Lead Queue Manager → Orchestrator → STT/TTS/LLM → Calendar → Event Store)

---

### 5.3 SLO Alerts

**Alerting Rules (Prometheus Alertmanager):**

```yaml
# NFR-001: STT Latency P95 < 500ms
- alert: STTLatencyP95High
  expr: histogram_quantile(0.95, autocalyst_stt_latency_seconds) > 0.5
  for: 5m
  labels:
    severity: critical
  annotations:
    summary: "STT P95 latency > 500ms for 5 min"

# NFR-002: Orchestrator Latency P95 < 1.5s
- alert: OrchestratorLatencyP95High
  expr: histogram_quantile(0.95, autocalyst_orchestrator_latency_seconds) > 1.5
  for: 5m
  labels:
    severity: critical
  annotations:
    summary: "Orchestrator P95 latency > 1.5s for 5 min"

# NFR-003: Uptime SLO 99.0% Rolling 7-Day
- alert: UptimeSLOBreach
  expr: |
    (
      sum(rate(autocalyst_calls_initiated_total[7d]))
      /
      (sum(rate(autocalyst_calls_initiated_total[7d])) + sum(rate(autocalyst_calls_failed_total[7d])))
    ) < 0.99
  for: 1h
  labels:
    severity: critical
  annotations:
    summary: "Uptime SLO < 99.0% over 7 days"

# NFR-004: Opt-Out Propagation Latency P95 < 5 min
- alert: OptOutPropagationLatencyP95High
  expr: histogram_quantile(0.95, autocalyst_opt_out_propagation_latency_seconds) > 300
  for: 10m
  labels:
    severity: critical
  annotations:
    summary: "Opt-Out propagation P95 > 5 min"

# Guardrail 4: Opt-Out-Fehlgriffe > 0.5%
- alert: OptOutMisgripesHigh
  expr: |
    (
      sum(autocalyst_calls_initiated_total{lead_in_dnc="true"})
      /
      sum(autocalyst_calls_initiated_total)
    ) > 0.005
  for: 1h
  labels:
    severity: critical
  annotations:
    summary: "Opt-Out-Fehlgriffe > 0.5% → Kampagnen-Stopp erforderlich"
```

---

## 6. Security & Privacy

### 6.1 PII-Minimierung & Verschlüsselung

**PII Collected:**
- `phone_number`, `first_name`, `last_name`, `email`, `transcript_summary`

**Encryption at Rest (NFR-005):**
- DB: AES-256 (AWS RDS encryption, Azure SQL TDE)
- S3: AES-256 (SSE-S3 or SSE-KMS)
- Columns: `phone_number`, `transcript_summary` → encrypted via application-level encryption (additional layer)

**Encryption in Transit:**
- TLS 1.3 for all API calls (Telephony, STT, LLM, Calendar)
- Certificate pinning for external providers

**PII Retention (13 Monate):**
- After 13 months: Anonymize (`phone_number` → SHA-256 hash, `transcript_summary` → DELETE)
- Soft-delete: `deleted_at` flag (GDPR Art. 17)

---

### 6.2 Secrets Rotation (90 Tage)

**Secrets Managed via AWS Secrets Manager / Azure Key Vault:**
- API Keys: Twilio, Vonage, Deepgram, OpenAI, Google Calendar, etc.
- OAuth Tokens: Google/Microsoft Calendar (auto-rotated via refresh tokens)
- DB Credentials: PostgreSQL, Redis

**Rotation Policy:**
- Auto-rotate every 90 days
- Alert 7 days before expiry
- Zero-downtime rotation (dual-key support)

---

### 6.3 DPA-Gate (NFR-010)

**Implementation:**
- Onboarding Flow: Tenant signup → DPA signature (DocuSign) → Go-Live enabled
- DPA Template: DACH-Standard (vorvalidiert mit Rechtsberatung)
- Status: `dpa_signed=true` in `tenants` table

**Enforcement:**
- API Gateway: `IF dpa_signed=false → 403 Forbidden` (alle API calls außer `/onboarding/*`)

---

### 6.4 Audit-Trail Append-Only (NFR-006)

**Implementation:**
- PostgreSQL `events` table: Insert-only permissions for app user
- Read-only permissions for audit queries
- Immutability: No UPDATE/DELETE (except soft-delete via `deleted_at`)

**Integrity Hashes (Event-Sourcing):**
- Each event: `integrity_hash = SHA-256(event_id + timestamp + payload)`
- Stored in `events.integrity_hash` column
- Verification: Cron job (daily) → recalculate hashes, alert on mismatch

---

### 6.5 GDPR Rights (CR-005)

**Right to Access (Art. 15):**
- API: `GET /api/v1/gdpr/export?phone_number={E.164}&tenant_id={uuid}`
- Response: JSON with all events for given phone_number (last 13 months)

**Right to Erasure (Art. 17):**
- API: `POST /api/v1/gdpr/delete`
  - Request: `{phone_number, tenant_id, reason}`
  - Action: Soft-delete (`deleted_at=now`), remove from `dnc_list` if requested
- Rare case (opt-out usually sufficient)

**Right to Object (Art. 21):**
- Opt-out mechanism (FR-009) satisfies this

---

## 7. Rollout-Plan & Feature-Flags

### 7.1 Milestones (M0–M6)

**M0: Foundation (Woche 1–4)**
- DB Schema (§3) deployed
- Event Store API (§1.9) live
- Campaign Scheduler (§1.1) + Lead Queue Manager (§1.2) MVP
- Feature Flags: `handover_enabled=false`, `multi_provider=false`

**M1: Core Call Flow (Woche 5–8)**
- Orchestrator Engine (§1.3) + Conversation AI (§1.4) integrated
- STT/TTS Service (§1.5) + Telephony Gateway (§1.6) live
- Sequence §2.1 (Outbound → Qualify → Booking) functional
- Feature Flags: `handover_enabled=false`, `calendar_csv_fallback=true` (ICS-only)

**M2: Retry & Compliance (Woche 9–12)**
- Retry Flow (§2.2) with Business-Hours Gate
- DNC List Manager (§1.7) + Opt-Out Processing (P95 < 5 min)
- Compliance Metrics: DNC 100%, KI-Disclosure 100%
- Feature Flags: `handover_enabled=false`

**M3: Calendar Integration (Woche 13–16)**
- Calendar Integration (§1.8) Google/Microsoft OAuth2
- 48h Lead-Time Enforcement (≥98% compliance)
- KPI-Events: T(IcsDelivered), T(EventCreated), T(EventAccepted)
- Feature Flags: `calendar_csv_fallback=false` (API-only)

**M4: Warm-Handover (Woche 17–20)**
- Warm-Handover Flow (§2.3) with handoverStatus flag
- SLA Tracking: P90 ≤ 10 Min (Business-Hours)
- Feature Flags: `handover_enabled=true`

**M5: Multi-Provider & Observability (Woche 21–24)**
- Multi-Provider Routing (§4.1) Twilio + Vonage
- Circuit Breaker, Health Probes, Failover
- SLO Alerts (§5.3) deployed
- Feature Flags: `multi_provider=true`

**M6: GA (General Availability) (Woche 25–26)**
- Security Audit (Penetration Test, GDPR Compliance Review)
- Load Testing (10k Leads/Day/Tenant)
- Documentation finalized
- Feature Flags: All enabled

---

### 7.2 Feature Flags

**Flag Management (LaunchDarkly / Unleash):**

```json
{
  "handover_enabled": {
    "default": false,
    "rollout": {
      "M4": true
    },
    "description": "Enables Warm-Handover flow (§2.3)"
  },
  "calendar_csv_fallback": {
    "default": true,
    "rollout": {
      "M3": false
    },
    "description": "Allows CSV fallback for Calendar slots (degrades KPI-Messbarkeit)"
  },
  "multi_provider": {
    "default": false,
    "rollout": {
      "M5": true
    },
    "description": "Enables Multi-Provider Routing (Twilio + Vonage)"
  },
  "retry_attempt_3_enabled": {
    "default": true,
    "description": "Enables 3rd retry attempt (Post-MVP: konfigurierbar per Tenant)"
  }
}
```

---

## 8. Open Points (max 10, Owner/TTR)

| # | Open Point | Owner | Target Resolution | Blocker? |
|---|-----------|-------|-------------------|----------|
| 1 | **ADR-006 Approval:** Confirm handover-as-flag approach (no new outcome token) | Product/Arch | Before M4 (Woche 17) | Yes (M4) |
| 2 | **ADR-009 Approval:** Confirm Cost Model & Provider Hedging strategy | Finance/Arch | Before M5 (Woche 21) | No |
| 3 | **Holiday-API Quelle:** Which DE public holiday API/dataset? (e.g., Feiertage-API.de) | DevOps | Woche 2 | No (hardcoded fallback) |
| 4 | **DB-Migration-Trigger:** When to migrate from PostgreSQL to EventStoreDB/DynamoDB? (>1M events/month) | Arch/DevOps | M6 (performance review) | No |
| 5 | **Calendar Fallback Scope:** Acceptable to support CSV slot import if dealer API unavailable? | Product | Before M3 (Woche 13) | Yes (M3) |
| 6 | **Multi-Tenant Priority:** Is multi-tenant isolation (NFR-007) required for MVP, or single-tenant acceptable? | Product | Woche 1 | Yes (DB Schema design) |
| 7 | **Security Audit Timing:** Pre-launch or post-MVP deployment? External auditor selection? | Security/Legal | Before M6 (Woche 25) | Yes (GA) |
| 8 | **LLM Provider Selection:** GPT-4, Claude-3.5-Sonnet, Gemini-Pro? Fallback strategy? | Arch/AI Team | Woche 3 | No (any model works for MVP) |
| 9 | **STT Provider Benchmark:** Deepgram vs. AssemblyAI latency test (DE language, P95 < 500ms) | DevOps | Woche 4 | No (parallel PoC) |
| 10 | **Cost Budget Approval:** €0.65/call external service cost acceptable for MVP? (1000 calls/month = €650/month) | Finance | Woche 1 | Yes (budget allocation) |

---

**Review state:** FINAL; pending ADR approvals (ADR-006: Handover als Flag, ADR-009: Cost Model & Provider Hedging).

**END OF TECH SPEC (v0.2 FINAL)**
