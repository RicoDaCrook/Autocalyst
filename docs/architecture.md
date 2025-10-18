# Autocalyst – Architecture Design (v0.2 FINAL)

**Status:** FINAL
**Version:** v0.2
**Date:** 2025-10-18
**Sources:** `docs/brief.md`, `docs/prd.md v0.2 (FINAL)`
**Phase:** BMAD A-Phase (Architecture)

**Changelog:**
- **v0.2 FINAL:** Business-Hours vereinheitlicht (08:00–18:00), Retry-Timings PRD-konform (T+3–4h, T+48h), Handover=Flag (kein neues Outcome), Feiertage/PLZ-Mapping (80xxx→Bayern), KPI-sicherer Calendar-Fallback, Appendix B (Cost Model), ADR-009 (Cost Model & Provider Hedging)

---

## 1. Ziele & Constraints

### 1.1 Inherited from PRD

**Non-Functional Requirements (NFR):**
- **NFR-001:** Speech-to-Text latency P95 <500 ms, P99 <700 ms (per utterance)
- **NFR-002:** Orchestrator decision latency P50 <1 s, P95 <1.5 s, P99 <2.5 s (from STT end to TTS start)
- **NFR-003:** Uptime SLA 99.5% monthly; SLO 99.0% rolling 7-day
- **NFR-004:** Opt-out propagation latency P95 <5 min (from opt-out utterance to DNC list update)
- **NFR-005:** PII encryption at rest (AES-256) and in transit (TLS 1.3+)
- **NFR-006:** Audit trail retention 13 months (immutable append-only log)
- **NFR-007:** Multi-tenant isolation (data, compute, telemetry)

**Service Level Objectives (SLO):**
- Monthly uptime ≥99.5% (SLA)
- Rolling 7-day uptime ≥99.0%
- P95 end-to-end call handling <5 s (dial → first TTS utterance)

**Compliance & Policy:**
- **CR-001:** Germany-only operation (DE phone numbers, DE business hours, DE data residency)
- **CR-002:** DNC compliance 100% (zero calls to opted-out numbers)
- **CR-003:** AI disclosure 100% (every call starts with "Dies ist ein automatisierter Anruf...")
- **CR-004:** 48-hour booking lead-time ≥98% compliance (max 2% exceptions allowed)
- **CR-005:** DSGVO/GDPR compliance (data subject rights, PII minimization, lawful basis Art. 6(1)(f) DSGVO)
- **CR-006:** Business-hours clock 08:00–18:00 DE time Mon–Fri (no weekends, no public holidays)

### 1.2 Key Constraints

**Business-Hours-Clock (für SLAs):** Mo–Fr, 08:00–18:00 CET/CEST; Wochenenden/Feiertage ausgenommen.
Alle zeitbasierten KPIs (48h-Kontakt, Retry-Timings) werden relativ zur Lead-lokalen Zeitzone berechnet;
Onboarding-/Revenue-SLAs nutzen Tenant-lokale Business-Hours.

- **Geographic:** DE-only (phone numbers, data residency, regulatory scope)
- **Temporal:** Business hours only (08:00–18:00 Mon–Fri DE time, excluding public holidays)
- **Legal:** DSGVO Art. 6(1)(f) legitimate interest; DNC 100%; 48h booking rule ≥98%
- **Performance:** STT P95 <500 ms, Orchestrator P95 <1.5 s, Uptime SLA 99.5%
- **Privacy:** PII encryption, EU data residency, audit trail 13 months

---

## 2. High-Level Architecture

### 2.1 Component Diagram (Textual)

```
┌─────────────────────────────────────────────────────────────────────┐
│                         Autocalyst System                           │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌───────────────┐      ┌───────────────┐      ┌──────────────┐   │
│  │  Campaign     │      │  Orchestrator │      │  Telephony   │   │
│  │  Scheduler    │─────▶│  Engine       │◀────▶│  Gateway     │   │
│  └───────────────┘      └───────────────┘      └──────────────┘   │
│         │                       │                      ▲           │
│         │                       │                      │           │
│         ▼                       ▼                      │           │
│  ┌───────────────┐      ┌───────────────┐             │           │
│  │  Lead Queue   │      │  Conversation │             │           │
│  │  Manager      │      │  AI (LLM)     │             │           │
│  └───────────────┘      └───────────────┘             │           │
│         │                       │                      │           │
│         │                       ▼                      │           │
│         │               ┌───────────────┐             │           │
│         │               │  STT / TTS    │─────────────┘           │
│         │               │  Service      │                         │
│         │               └───────────────┘                         │
│         │                                                         │
│         ▼                                                         │
│  ┌───────────────┐      ┌───────────────┐      ┌──────────────┐ │
│  │  DNC List     │      │  Calendar     │      │  Event       │ │
│  │  Manager      │      │  Integration  │      │  Store       │ │
│  └───────────────┘      └───────────────┘      └──────────────┘ │
│         │                       │                      ▲         │
│         │                       │                      │         │
│         └───────────────────────┴──────────────────────┘         │
│                                                                   │
│  ┌───────────────────────────────────────────────────────────┐   │
│  │  Control Plane: Metrics, Logging, Audit, Alerts          │   │
│  └───────────────────────────────────────────────────────────┘   │
│                                                                   │
└───────────────────────────────────────────────────────────────────┘
```

### 2.2 Component Rationale

| Component | Responsibility | Justification |
|-----------|---------------|---------------|
| **Campaign Scheduler** | Load leads from CSV/API; schedule outbound calls per business-hours clock; enforce retry cadence (Attempt 1: immediate, Attempt 2: T+3–4h, Attempt 3: T+48h) | Centralizes temporal logic (FR-001, FR-003, CR-006); decouples campaign mgmt from real-time orchestration |
| **Lead Queue Manager** | Maintains call queue; dequeues next lead; checks DNC status; enforces 3-attempt limit | Single source of truth for lead state (FR-003, CR-002); prevents duplicate/unauthorized calls |
| **Orchestrator Engine** | Real-time call state machine; routes audio ↔ STT/TTS/LLM; executes conversation script; emits outcome events | Core intelligence (FR-002, FR-005, FR-006, FR-007, FR-008); meets NFR-002 latency budget |
| **Conversation AI (LLM)** | Qualifies lead via script (Prio 1–3 pain points); proposes appointment slot(s); handles objections; detects opt-out/disqualification | Script-guided dialogue (FR-005); flexibility for edge cases; detect opt-out (CR-002, FR-009) |
| **STT/TTS Service** | Speech ↔ text; low latency (NFR-001); German language | Real-time voice interaction; STT P95 <500 ms critical for user experience |
| **Telephony Gateway** | SIP/WebRTC trunk; dial DE numbers; manage call legs; record audio (optional) | Carrier integration; legal recording (optional CR-005 compliance) |
| **DNC List Manager** | Store opted-out phone numbers; propagate opt-out <5 min P95 (NFR-004); expose API for pre-call check | CR-002 100% compliance; NFR-004 propagation SLO |
| **Calendar Integration** | Query dealer calendar; propose slots ≥48h future; book confirmed appointments | FR-006 slot proposal; CR-004 48h rule ≥98% compliance; FR-010 handover |
| **Event Store** | Immutable append-only log; store all events (Event Schema v1); retention 13 months | NFR-006 audit trail; analytics substrate; compliance evidence |
| **Control Plane** | Metrics (Prometheus/Grafana); structured logs; alerting (PagerDuty); audit queries | NFR-003 uptime monitoring; FR-011 dashboard; incident response |

---

## 3. Sequence Diagrams (Textual)

### 3.1 Outbound Call → Qualification → Slot Proposal → Booking (≥48h)

```
Actor: Campaign Scheduler
Actor: Lead Queue Manager
Actor: Orchestrator Engine
Actor: Telephony Gateway
Actor: STT/TTS Service
Actor: Conversation AI (LLM)
Actor: Calendar Integration
Actor: DNC List Manager
Actor: Event Store

1. Campaign Scheduler → Lead Queue Manager: enqueue(lead_id, attempt=1, scheduled_time)
2. Lead Queue Manager → DNC List Manager: is_opted_out(phone_number)?
3. DNC List Manager → Lead Queue Manager: false
4. Lead Queue Manager → Orchestrator Engine: initiate_call(lead_id, phone_number, attempt=1)
5. Orchestrator Engine → Event Store: emit(CALL_INITIATED)
6. Orchestrator Engine → Telephony Gateway: dial(phone_number)
7. Telephony Gateway → Orchestrator Engine: call_answered
8. Orchestrator Engine → Event Store: emit(CALL_CONNECTED)
9. Orchestrator Engine → TTS Service: speak("Dies ist ein automatisierter Anruf von Autocalyst...")
10. TTS Service → Telephony Gateway: audio_stream
11. Orchestrator Engine → STT Service: listen()
12. STT Service → Orchestrator Engine: transcript("Ja, hallo?")
13. Orchestrator Engine → Conversation AI: qualify_lead(transcript, script_step=intro)
14. Conversation AI → Orchestrator Engine: response("Haben Sie aktuell Probleme mit defekten Katalysatoren?")
15. Orchestrator Engine → TTS Service: speak(response)
16. [Repeat steps 11–15 for Prio 1–3 pain points per script]
17. Conversation AI → Orchestrator Engine: qualification_result=QUALIFIED
18. Orchestrator Engine → Calendar Integration: get_available_slots(dealer_id, min_lead_time=48h)
19. Calendar Integration → Orchestrator Engine: [slot1: 2025-10-22T10:00, slot2: 2025-10-22T14:00]
20. Orchestrator Engine → Conversation AI: propose_slots([slot1, slot2])
21. Conversation AI → Orchestrator Engine: response("Passt Ihnen Dienstag 10 Uhr oder 14 Uhr besser?")
22. Orchestrator Engine → TTS Service: speak(response)
23. STT Service → Orchestrator Engine: transcript("10 Uhr passt.")
24. Conversation AI → Orchestrator Engine: slot_confirmed=slot1
25. Orchestrator Engine → Calendar Integration: book_appointment(dealer_id, slot1, lead_id)
26. Calendar Integration → Orchestrator Engine: booking_confirmed(appointment_id)
27. Orchestrator Engine → Event Store: emit(CALL_OUTCOME, outcome='CONNECTED_QUALIFIED_BOOKED', appointment_id, slot=slot1)
28. Orchestrator Engine → Telephony Gateway: hangup()
29. Event Store: persist(event)
```

**Notes:**
- AI disclosure (step 9) satisfies CR-003 (100% compliance)
- DNC check (step 2) satisfies CR-002 (100% compliance)
- 48h lead-time check (step 18) satisfies CR-004 (≥98% compliance)
- All events persisted to Event Store (NFR-006 audit trail)

---

### 3.2 Retry Flow (Attempt 1–3 with Timing)

```
Actor: Campaign Scheduler
Actor: Lead Queue Manager
Actor: Orchestrator Engine
Actor: Telephony Gateway
Actor: Event Store

--- Attempt 1 (immediate) ---
1. Campaign Scheduler → Lead Queue Manager: enqueue(lead_id, attempt=1, scheduled_time=now)
2. Lead Queue Manager → Orchestrator Engine: initiate_call(lead_id, attempt=1)
3. Orchestrator Engine → Telephony Gateway: dial(phone_number)
4. Telephony Gateway → Orchestrator Engine: no_answer (timeout 30s)
5. Orchestrator Engine → Event Store: emit(CALL_OUTCOME, outcome='NO_ANSWER', attempt=1)
6. Orchestrator Engine → Lead Queue Manager: call_failed(lead_id, outcome='NO_ANSWER', attempt=1)

--- Retry Logic ---
7. Lead Queue Manager: check retry_policy(attempt=1) → reschedule(attempt=2, delay=T+3–4h, within 08:00–18:00 Mon–Fri)
8. Lead Queue Manager → Campaign Scheduler: schedule_retry(lead_id, attempt=2, scheduled_time=T+3–4h ±15min jitter)

--- Attempt 2 (T+3–4h later) ---
9. Campaign Scheduler → Lead Queue Manager: enqueue(lead_id, attempt=2, scheduled_time=T+3–4h, business-hours-gate: 08:00–18:00)
10. Lead Queue Manager → Orchestrator Engine: initiate_call(lead_id, attempt=2)
11. Orchestrator Engine → Telephony Gateway: dial(phone_number)
12. Telephony Gateway → Orchestrator Engine: voicemail_detected
13. Orchestrator Engine → TTS Service: speak("Dies ist Autocalyst. Wir rufen später nochmal an. Auf Wiederhören.")
14. Orchestrator Engine → Event Store: emit(CALL_OUTCOME, outcome='VOICEMAIL', attempt=2)
15. Orchestrator Engine → Lead Queue Manager: call_failed(lead_id, outcome='VOICEMAIL', attempt=2)

--- Retry Logic ---
16. Lead Queue Manager: check retry_policy(attempt=2) → reschedule(attempt=3, delay=T+48h, within 08:00–18:00 Mon–Fri)
17. Lead Queue Manager → Campaign Scheduler: schedule_retry(lead_id, attempt=3, scheduled_time=T+48h ±15min jitter)

--- Attempt 3 (T+48h later from Attempt 2) ---
18. Campaign Scheduler → Lead Queue Manager: enqueue(lead_id, attempt=3, scheduled_time=T+48h, business-hours-gate: 08:00–18:00)
19. Lead Queue Manager → Orchestrator Engine: initiate_call(lead_id, attempt=3)
20. Orchestrator Engine → Telephony Gateway: dial(phone_number)
21. Telephony Gateway → Orchestrator Engine: call_answered
22. [... conversation proceeds ...]
23. Orchestrator Engine → Event Store: emit(CALL_OUTCOME, outcome='CONNECTED_QUALIFIED_BOOKED', attempt=3)

--- Final State ---
24. Lead Queue Manager: mark_lead_completed(lead_id, final_outcome='CONNECTED_QUALIFIED_BOOKED')
```

**Notes:**
Attempt 1 → 2: T+3–4h (±15 min Jitter), innerhalb der Lead-lokalen Business-Hours (Mo–Fr 08:00–18:00).
Attempt 2 → 3: T+48h (±15 min Jitter), innerhalb der Lead-lokalen Business-Hours (Mo–Fr 08:00–18:00).
Maximal 3 Attempts; danach Stopp (Post-MVP konfigurierbar).
- Max 3 attempts per FR-003
- Business-hours enforcement: all scheduled_time values must fall within 08:00–18:00 Mon–Fri DE (CR-006)
- Each attempt logged to Event Store (NFR-006)

---

### 3.3 Warm Handover (Live Transfer to Dealer)

```
Actor: Orchestrator Engine
Actor: Conversation AI (LLM)
Actor: Telephony Gateway
Actor: Calendar Integration
Actor: Event Store

--- Pre-conditions: Lead qualified, dealer available for immediate handover ---

1. Conversation AI → Orchestrator Engine: handover_requested(reason="lead prefers immediate human contact")
2. Orchestrator Engine → Calendar Integration: is_dealer_available_now(dealer_id)?
3. Calendar Integration → Orchestrator Engine: available=true, dealer_phone="+49..."
4. Orchestrator Engine → TTS Service: speak("Einen Moment bitte, ich verbinde Sie mit unserem Berater.")
5. Orchestrator Engine → Telephony Gateway: hold_customer()
6. Orchestrator Engine → Telephony Gateway: dial_dealer(dealer_phone)
7. Telephony Gateway → Orchestrator Engine: dealer_answered
8. Orchestrator Engine → Telephony Gateway: brief_dealer(context="Qualified lead, Prio 1+2+3 confirmed, ready to book")
9. Orchestrator Engine → Telephony Gateway: bridge_calls(customer_leg, dealer_leg)
10. Orchestrator Engine → Event Store: emit(WARM_HANDOVER, dealer_id, handover_time)
11. Telephony Gateway → Orchestrator Engine: call_ended (either party hangs up)
12. Orchestrator Engine → Event Store: emit(CALL_OUTCOME, outcome='CONNECTED_QUALIFIED_CALLBACK', handoverStatus='HANDOVER_ACCEPTED', duration, dealer_id)
13. Orchestrator Engine: cleanup()
```

**Notes:**
- FR-010 warm handover support
- Handover tracked via `handoverStatus` flag (not a separate outcome token; see Section 4.1)
- Dealer briefing (step 8) provides context (lead state, qualification results)
- Event Store captures handover event for analytics (FR-011)

---

## 4. Daten- & Event-Modell

### 4.1 Event Schema v1 (from brief.md)

**Strict adherence to defined outcome tokens:**

```json
{
  "event_id": "uuid",
  "timestamp": "ISO8601",
  "tenant_id": "string",
  "lead_id": "string",
  "campaign_id": "string",
  "phone_number": "E.164",
  "attempt_number": 1-3,
  "outcome": "ENUM",
  "appointment_id": "uuid | null",
  "appointment_slot": "ISO8601 | null",
  "call_duration_sec": "int | null",
  "transcript_summary": "string | null",
  "opt_out_detected": "bool",
  "dealer_id": "string | null"
}
```

**Outcome Enum (EXACT tokens, NO wildcards):**
- `CONNECTED_QUALIFIED_BOOKED` → FR-006 success (slot booked)
- `CONNECTED_DISQUALIFIED` → FR-005 script determined not a fit
- `CONNECTED_QUALIFIED_CALLBACK` → FR-007 lead requested callback
- `VOICEMAIL` → FR-004 voicemail detected
- `NO_ANSWER` → FR-003 no answer after timeout
- `OPT_OUT` → FR-009 explicit opt-out
- `CALL_BACK_LATER` → FR-007 lead asked to call back later
- `TECHNICAL_FAILURE` → system/network error

**Additional Events (not outcome, but logged):**
- `CALL_INITIATED` → call dialing started
- `CALL_CONNECTED` → call answered
- `WARM_HANDOVER` → handover to dealer (FR-010)

**Additional Event Fields:**
- `handoverStatus`: 'NONE' | 'REQUESTED' | 'HANDOVER_ACCEPTED' | 'FAILED'
- `handoverTs`: Timestamp des Handover-Requests

**Hinweis:** Outcome-Tokens bleiben exakt:
`['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK',
 'VOICEMAIL','NO_ANSWER','OPT_OUT','CALL_BACK_LATER','TECHNICAL_FAILURE']`.

### 4.2 Lead State Machine

```
States:
- PENDING → initial state after CSV upload
- QUEUED → scheduled for outbound call (attempt N)
- DIALING → call in progress
- CONNECTED → call answered, conversation active
- COMPLETED → final outcome reached (any outcome token above)
- DNC → opted out (terminal state, no further calls)

Transitions:
PENDING → QUEUED (campaign scheduler enqueues)
QUEUED → DIALING (orchestrator initiates call)
DIALING → CONNECTED (call answered)
DIALING → COMPLETED (no answer, voicemail, technical failure)
CONNECTED → COMPLETED (qualified booked, disqualified, opt-out, callback, etc.)
CONNECTED → DNC (opt-out detected)
COMPLETED → QUEUED (retry logic if attempt <3 and outcome allows retry)
```

### 4.3 DNC List Schema

```json
{
  "phone_number": "E.164",
  "opted_out_at": "ISO8601",
  "tenant_id": "string",
  "source": "CALL | MANUAL | IMPORT",
  "reason": "string | null"
}
```

**Propagation SLO:** P95 <5 min from opt-out utterance to DNC list update (NFR-004)

**Implementation:** In-memory cache + persistent DB; cache invalidation <5 min P95

---

## 5. Policy/Compliance Mechanics

### 5.1 DNC Compliance (100%, CR-002)

**Mechanism:**
1. **Pre-call check:** Lead Queue Manager queries DNC List Manager before every dial attempt
2. **Real-time opt-out:** Conversation AI detects opt-out phrases ("keine weiteren Anrufe", "nicht mehr anrufen", etc.)
3. **Immediate propagation:** Orchestrator emits `OPT_OUT` event → DNC List Manager ingests within P95 <5 min (NFR-004)
4. **Hard block:** Any lead in DNC state cannot transition to QUEUED (enforced at queue manager level)

**Verification:**
- Daily automated test: attempt to enqueue opted-out lead → expect hard rejection
- Audit log query: `SELECT COUNT(*) FROM events WHERE phone_number IN (SELECT phone_number FROM dnc_list) AND outcome != 'OPT_OUT'` → must return 0

### 5.2 AI Disclosure (100%, CR-003)

**Mechanism:**
- Every call script starts with: "Dies ist ein automatisierter Anruf von Autocalyst, einem KI-gestützten Assistenten. Möchten Sie fortfahren?"
- TTS utterance logged in Event Store with `ai_disclosure=true` flag
- Orchestrator enforces: no STT/LLM interaction until disclosure TTS completes

**Verification:**
- Audit query: `SELECT COUNT(*) FROM events WHERE outcome LIKE 'CONNECTED_%' AND ai_disclosure != true` → must return 0

### 5.3 48-Hour Booking Lead-Time (≥98% compliance, CR-004)

**Mechanism:**
1. Calendar Integration API: `get_available_slots(dealer_id, min_lead_time=48h)`
2. Only slots ≥48h from now are proposed by Conversation AI
3. **Exception handling:** If no ≥48h slots available, Conversation AI may propose <48h slot with explicit customer consent ("Wir haben nur morgen 10 Uhr frei. Passt das kurzfristig?")
4. Exception counter: Event Store tags such bookings with `lead_time_exception=true`

**Verification:**
- Monthly report: `SELECT COUNT(*) FROM events WHERE outcome='CONNECTED_QUALIFIED_BOOKED' AND lead_time_exception=true` / total bookings ≤2%

### 5.4 Business-Hours Clock (CR-006)

**Mechanism:**
- Campaign Scheduler enforces: no calls scheduled outside 08:00–18:00 Mon–Fri DE time
- Feiertage: bundeslandspezifisch. Mapping: PLZ→Bundesland (z. B. 80xxx→Bayern).
  Quelle: interne Feiertags-Tabelle oder DE-Holiday-API (täglich gecacht).
- Calls nur 08:00–18:00 (Lead-lokal) und nicht an lokalen Feiertagen.
- Retry logic respects business hours (e.g., if T+3h retry falls on Saturday, defer to Monday 08:00)

**Verification:**
- Audit query: `SELECT * FROM events WHERE EXTRACT(HOUR FROM timestamp) NOT BETWEEN 8 AND 18 OR EXTRACT(DOW FROM timestamp) IN (0,6)` → must return 0 (excluding system/background events)

---

## 6. NFR Strategies

### 6.1 STT Latency (NFR-001: P95 <500 ms, P99 <700 ms)

**Technical Measures:**
- **Provider selection:** Prefer low-latency STT API (e.g., Deepgram, AssemblyAI streaming mode)
- **Streaming:** Use streaming STT (partial results) to overlap processing with audio capture
- **Network:** Deploy STT service in EU-Central-1 (minimize round-trip to DE)
- **Monitoring:** P95/P99 latency tracked per utterance; alert if P95 >500 ms for 5 consecutive minutes

**Fallback:**
- If STT P95 degrades >500 ms: auto-scale STT service (horizontal scaling)
- If persistent degradation: switch to backup STT provider (ADR-002)

### 6.2 Orchestrator Latency (NFR-002: P50 <1 s, P95 <1.5 s, P99 <2.5 s)

**Technical Measures:**
- **LLM streaming:** Use streaming LLM responses (emit first tokens ASAP)
- **Caching:** Cache script-based responses (e.g., intro, disclosure, standard objections)
- **Async I/O:** Non-blocking calls to STT/TTS/LLM/Calendar APIs
- **Resource allocation:** Dedicated compute pool for Orchestrator (no shared tenancy with batch jobs)

**Fallback:**
- If P95 >1.5 s: auto-scale Orchestrator pods; prioritize real-time calls over retries

### 6.3 Uptime SLA/SLO (NFR-003: 99.5% monthly SLA, 99.0% rolling 7-day SLO)

**Technical Measures:**
- **Redundancy:** Multi-AZ deployment (3 availability zones in EU-Central-1)
- **Health checks:** Kubernetes liveness/readiness probes every 10s
- **Circuit breakers:** Fail fast on downstream service degradation (STT/LLM/Telephony)
- **Graceful degradation:** If Calendar API down, fallback to "callback" outcome instead of crash
- **Incident response:** PagerDuty alerts on P1 (uptime <99.0% rolling 1h); on-call escalation <15 min

**Error Budget:**
- Monthly SLA 99.5% = 216 min downtime allowed
- Rolling 7-day SLO 99.0% = 100.8 min downtime allowed per week
- Burn rate alert: if >50% error budget consumed in <3 days, trigger incident review

### 6.4 Opt-Out Propagation (NFR-004: P95 <5 min)

**Technical Measures:**
- **Event-driven:** Orchestrator emits `OPT_OUT` event → DNC List Manager subscribes via message queue (SQS/Kafka)
- **In-memory cache:** DNC List Manager maintains in-memory cache (Redis) with TTL <5 min
- **Cache invalidation:** On new opt-out, invalidate cache entry immediately + broadcast to all Lead Queue Manager instances
- **Monitoring:** Track `opt_out_propagation_latency` (timestamp of opt-out event → timestamp of DNC cache update); P95 <5 min alert

---

## 7. Build vs. Buy Decisions

| Component | Decision | Rationale | Fallback Plan |
|-----------|----------|-----------|---------------|
| **Telephony** | **BUY** (Twilio/Vonage) | SIP trunk provisioning, DE number compliance, carrier relationships complex to build; Twilio has DE presence + GDPR compliance | Fallback: Vonage as secondary provider; contract both for redundancy (ADR-001) |
| **STT** | **BUY** (Deepgram/AssemblyAI) | German language model + low latency (<500 ms P95) requires significant ML investment; commercial providers meet NFR-001 | Fallback: Google Speech-to-Text (slower but reliable); multi-provider routing based on latency SLO (ADR-002) |
| **TTS** | **BUY** (ElevenLabs/Google TTS) | Natural-sounding German voice critical for user experience; build cost high | Fallback: Google TTS (lower quality but stable); pregenerate common phrases to reduce runtime latency (ADR-003) |
| **LLM** | **BUY** (OpenAI GPT-4/Anthropic Claude) | Conversational AI + script adherence + edge case handling requires frontier model; fine-tuning possible but base model sufficient for MVP | Fallback: Azure OpenAI (EU deployment) for data residency; prompt engineering + RAG for script compliance (ADR-004) |
| **Calendar** | **BUILD** (simple REST API wrapper) | Dealer calendar systems are bespoke (often Google Calendar, Outlook, or custom CRM); thin adapter layer suffices | Fallback: CSV-/manueller Fallback ist nur zulässig, wenn KPI-Messbarkeit erhalten bleibt: T(IcsDelivered), T(EventCreated), T(EventAccepted) müssen erfasst werden. Falls ICS-/API-Events nicht zuverlässig geloggt werden können, ist CSV-Fallback als Post-MVP zu kennzeichnen, um KPIs „Kalender-Buchungserfolg" und „Kalender-Annahme" nicht zu verwässern. (ADR-005) |
| **HLR/Carrier Lookup** | **BUY** (Twilio Lookup API) | Validate DE phone numbers, detect mobile/landline, check reachability; low-volume usage (<10k lookups/month) | Fallback: libphonenumber (open-source) for basic validation; skip carrier lookup if budget-constrained (ADR-007) |

**Cost Estimate (monthly, for 1000 calls/month MVP):**
- Telephony (Twilio): ~€200 (€0.02/min * 10 min avg * 1000 calls)
- STT (Deepgram): ~€100 (€0.0048/min * 10 min * 1000 calls)
- TTS (ElevenLabs): ~€50 (€0.003/char * ~500 char avg * 1000 calls)
- LLM (OpenAI GPT-4): ~€300 (€0.03/1k tokens * ~10k tokens * 1000 calls)
- **Total external services:** ~€650/month for 1000 calls (€0.65/call)

---

## 8. Security/Privacy

### 8.1 Multi-Tenant Isolation (NFR-007)

**Mechanism:**
- **Data:** Every DB table has `tenant_id` column; row-level security enforced via ORM/query filters
- **Compute:** Kubernetes namespaces per tenant (optional for MVP; shared namespace with tenant_id enforcement acceptable)
- **Telemetry:** Metrics/logs tagged with `tenant_id`; Grafana dashboards scoped by tenant

**Verification:**
- Penetration test: attempt cross-tenant data access → expect 403 Forbidden
- Audit query: `SELECT COUNT(*) FROM events WHERE tenant_id != <expected>` (run per tenant) → must return 0

### 8.2 Audit Trail (NFR-006)

**Mechanism:**
- **Event Store:** Append-only log (PostgreSQL with insert-only permissions, or dedicated event DB like EventStoreDB)
- **Retention:** 13 months (CR-005 GDPR compliance)
- **Immutability:** No UPDATE/DELETE operations allowed; soft-delete via `deleted_at` flag if legally required (GDPR Art. 17 right to erasure)

**Schema:**
```sql
CREATE TABLE events (
  event_id UUID PRIMARY KEY,
  timestamp TIMESTAMPTZ NOT NULL,
  tenant_id VARCHAR NOT NULL,
  event_type VARCHAR NOT NULL,
  payload JSONB NOT NULL,
  created_at TIMESTAMPTZ DEFAULT NOW()
);
-- Insert-only permission for app user; read-only for audit queries
```

### 8.3 Secrets Management

**Mechanism:**
- **Storage:** AWS Secrets Manager / Azure Key Vault (API keys for Twilio, OpenAI, etc.)
- **Rotation:** Auto-rotate secrets every 90 days
- **Access:** IAM roles with least-privilege principle; no hardcoded secrets in code/config

### 8.4 PII Minimization (CR-005 GDPR)

**Mechanism:**
- **Collection:** Only collect phone_number, lead_id, dealer_id (no name, address unless explicitly needed for booking)
- **Encryption at rest:** AES-256 for DB columns (phone_number, transcript_summary)
- **Encryption in transit:** TLS 1.3 for all API calls (Telephony, STT, LLM, Calendar)
- **Retention:** 13 months audit trail; afterward, anonymize PII (replace phone_number with hash, delete transcripts)

**GDPR Rights:**
- **Right to access (Art. 15):** API endpoint to export all events for given phone_number
- **Right to erasure (Art. 17):** Soft-delete events (set `deleted_at`); remove from DNC list if requested (rare, but required)
- **Right to object (Art. 21):** Opt-out mechanism (FR-009) satisfies this

### 8.5 Data Residency (CR-001, CR-005)

**Mechanism:**
- **Hosting:** All data stored in EU-Central-1 (Frankfurt) AWS region
- **Third-party processors:** DPA signed with Twilio, Deepgram, OpenAI (GDPR Art. 28)
- **Data transfer:** No data transferred outside EU (if using OpenAI, use Azure OpenAI EU instance)

---

## 9. ADR List (Architecture Decision Records)

**Status: All ADRs are PROPOSED (not final)**

### ADR-001: Multi-Provider Telephony Redundancy
**Decision:** Contract both Twilio and Vonage; route 90% traffic to Twilio, 10% to Vonage for testing; failover to Vonage if Twilio SLA breach.
**Rationale:** NFR-003 uptime SLA 99.5% requires redundancy; single telephony provider is SPOF.
**Open Question:** Cost vs. reliability trade-off; Vonage contract terms?

### ADR-002: Multi-Provider STT Routing
**Decision:** Primary STT = Deepgram (lowest latency); fallback = Google STT if Deepgram P95 >500 ms for >5 min.
**Rationale:** NFR-001 strict latency requirement; single provider risk.
**Open Question:** How to seamlessly switch mid-call if STT provider degrades?

### ADR-003: TTS Phrase Caching
**Decision:** Pregenerate TTS audio for common script phrases (intro, disclosure, objections); store in CDN; stream on-demand for dynamic content.
**Rationale:** Reduce runtime TTS latency; improve Orchestrator P50 latency (NFR-002).
**Open Question:** Cache invalidation strategy if script changes?

### ADR-004: LLM Prompt Engineering vs. Fine-Tuning
**Decision:** MVP uses prompt engineering (script embedded in system prompt); defer fine-tuning to post-MVP.
**Rationale:** Faster iteration; fine-tuning requires labeled data (not available yet).
**Open Question:** At what scale does fine-tuning become ROI-positive?

### ADR-005: Calendar Integration Strategy
**Decision:** Build thin adapter layer (REST API) that translates dealer calendar APIs (Google/Outlook/custom) to unified internal schema.
**Rationale:** Dealer systems are heterogeneous; adapter pattern keeps core logic clean.
**Open Question:** How to handle dealers without API (manual CSV import acceptable for MVP)?

### ADR-006: Handover als Flag (kein neues Outcome)
**Decision:** Handover via `handoverStatus` flag tracked (not a separate outcome token); outcome remains one of the 8 defined tokens.
**Rationale:** PRD-Traceability & KPI-Kompatibilität; avoids schema divergence.
**Status:** PROPOSED.

### ADR-007: HLR Lookup Cost vs. Value
**Decision:** Use Twilio Lookup API for phone validation (mobile/landline detection); skip reachability check (cost €0.005/lookup).
**Rationale:** Validate DE numbers to avoid wasted dials; reachability check low ROI for MVP.
**Open Question:** At what dial failure rate does reachability check become cost-effective?

### ADR-008: Event Store Technology
**Decision:** PostgreSQL with insert-only permissions for MVP; consider EventStoreDB or AWS DynamoDB for scale (>1M events/month).
**Rationale:** PostgreSQL simple, well-understood; JSONB column for flexible schema; migration path exists.
**Open Question:** When to trigger migration (event volume threshold? query performance degradation?)?

### ADR-009: Cost Model & Provider Hedging
**Decision:** Cost model per Appendix B; multi-provider hedging (Primary/Fallback) for STT/LLM/Telephony.
**Rationale:** Sensitivität verankert; Guardrail „Cost-per-Meeting 50–70 €" requires tight cost control.
**Status:** PROPOSED.

---

## 10. Traceability: FR/NFR/CR → Architecture

| Requirement ID | PRD Section | Architecture Component(s) | Flow/Mechanism |
|----------------|-------------|---------------------------|----------------|
| **FR-001** | Lead ingestion via CSV/API | Campaign Scheduler, Lead Queue Manager | CSV → parse → enqueue with tenant_id |
| **FR-002** | Outbound call orchestration | Orchestrator Engine, Telephony Gateway | Sequence 3.1 (dial → connect → conversation) |
| **FR-003** | Max 3 attempts, retry cadence | Lead Queue Manager, Campaign Scheduler | Sequence 3.2 (Attempt 1/2/3 with +24h/+48h delays) |
| **FR-004** | Voicemail detection | Telephony Gateway (AMD), Orchestrator | Sequence 3.2 step 12 (voicemail_detected) |
| **FR-005** | Conversation script (Prio 1–3) | Conversation AI (LLM), Orchestrator | Sequence 3.1 steps 13–17 (qualify_lead per script) |
| **FR-006** | Appointment slot proposal | Calendar Integration, Conversation AI | Sequence 3.1 steps 18–26 (get_slots → propose → book) |
| **FR-007** | Callback/reschedule handling | Conversation AI → outcome `CONNECTED_QUALIFIED_CALLBACK` | Event Store logs callback request; manual follow-up (out of scope for MVP auto-reschedule) |
| **FR-008** | Call outcome logging | Event Store | All sequences end with emit(CALL_OUTCOME) |
| **FR-009** | Opt-out detection | Conversation AI, DNC List Manager | Section 5.1 (real-time opt-out → DNC propagation <5 min) |
| **FR-010** | Warm handover | Orchestrator, Telephony Gateway | Sequence 3.3 (bridge_calls to dealer) |
| **FR-011** | Dashboard (outcomes, conversion, trends) | Event Store → analytics queries; Grafana | Event Schema v1 enables SQL aggregations (GROUP BY outcome, dealer_id, etc.) |
| **NFR-001** | STT latency P95 <500 ms | STT Service, monitoring | Section 6.1 (streaming STT, EU deployment, alerts) |
| **NFR-002** | Orchestrator latency P50 <1 s, P95 <1.5 s | Orchestrator Engine, LLM | Section 6.2 (streaming LLM, caching, async I/O) |
| **NFR-003** | Uptime SLA 99.5%, SLO 99.0% | All components, Control Plane | Section 6.3 (multi-AZ, health checks, error budget) |
| **NFR-004** | Opt-out propagation P95 <5 min | DNC List Manager, Event Store | Section 6.4 (event-driven, Redis cache, invalidation) |
| **NFR-005** | PII encryption (AES-256, TLS 1.3) | Event Store, DB layer, API gateways | Section 8.4 (DB column encryption, TLS enforcement) |
| **NFR-006** | Audit trail 13 months | Event Store | Section 8.2 (append-only log, retention policy) |
| **NFR-007** | Multi-tenant isolation | All components (tenant_id scoping) | Section 8.1 (row-level security, namespace isolation) |
| **CR-001** | Germany-only, DE data residency | Telephony Gateway (DE numbers), AWS EU-Central-1 | Section 8.5 (data residency, DPA with processors) |
| **CR-002** | DNC compliance 100% | DNC List Manager, Lead Queue Manager | Section 5.1 (pre-call check, hard block, audit query) |
| **CR-003** | AI disclosure 100% | Orchestrator, TTS Service | Section 5.2 (script intro, disclosure flag in Event Store) |
| **CR-004** | 48h booking lead-time ≥98% | Calendar Integration, Conversation AI | Section 5.3 (min_lead_time=48h filter, exception counter ≤2%) |
| **CR-005** | GDPR compliance (Art. 6(1)(f), data subject rights) | Event Store, DNC List Manager, PII encryption | Section 8.4 (GDPR rights APIs, retention, anonymization) |
| **CR-006** | Business-hours clock (08:00–18:00 Mon–Fri DE) | Campaign Scheduler | Section 5.4 (scheduling enforcement, public holiday calendar, PLZ→Bundesland mapping) |

---

## Review Checklist: Was ich für den nächsten Review von euch brauche

- [ ] **ADR-006 Approval:** Confirm handover-as-flag approach (no new outcome token)?
- [ ] **Build/Buy Sign-Off:** Approve proposed vendors (Twilio/Deepgram/ElevenLabs/OpenAI) or suggest alternatives?
- [ ] **Cost Budget:** Confirm €0.65/call external service cost is acceptable for MVP (1000 calls/month = €650/month)?
- [ ] **48h Exception Threshold:** Validate ≤2% exception rate for CR-004, or adjust to stricter threshold (e.g., ≤1%)?
- [ ] **Warm Handover Scope:** Is FR-010 warm handover in-scope for MVP, or defer to post-MVP?
- [ ] **Calendar Fallback:** Acceptable to support manual CSV slot import if dealer API unavailable, or require API-only?
- [ ] **ADR-008 Event Store Tech:** PostgreSQL sufficient for MVP, or prefer EventStoreDB/DynamoDB upfront?
- [ ] **Public Holiday Calendar Source:** Which DE public holiday API/dataset to use (e.g., Feiertage-API.de)?
- [ ] **Multi-Tenant Priority:** Is multi-tenant isolation (NFR-007) required for MVP, or single-tenant acceptable initially?
- [ ] **Security Audit Timing:** When to schedule penetration test (pre-launch or post-MVP deployment)?

---

## Appendix B: Cost Model (MVP)

Annahmen je erfolgreichem CONNECTED-Call:
- Dial/Carrier: ~€0,05/Min.
- STT: ~€0,01/Min.
- TTS: ~€0,01/Min.
- LLM: ~€0,02/Turn (Ziel 3–5 Turns/Gespräch)
- Avg. Talk-Time: 3–5 Min.

Abgeleitete Kosten: ~€0,60–€0,75 pro Call (Provider & Talk-Time abhängig).
Verknüpfung Guardrail „Cost-per-Meeting 50–70 €":
Kosten/Meeting ≈ (Kosten/Call × Calls/Meeting). Sensitivität:
+1 Min. Talk-Time → +€0,07–€0,10/Call; +1 LLM-Turn → +€0,02.
Maßnahmen: Prompt/Turn-Reduktion, STT/TTS-Wechsel, Multi-Provider-Hedging.

---

**Review state:** FINAL; pending ADR approvals (ADR-006: Handover als Flag, ADR-009: Cost Model & Provider Hedging).

**END OF ARCHITECTURE v0.2 (FINAL)**
