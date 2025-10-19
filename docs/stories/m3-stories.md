# M3 Story Breakdown (TCK-018 through TCK-024)

## Story Overview

| Ticket | Title | Epic | Size | Priority | Status |
|--------|-------|------|------|----------|--------|
| TCK-018 | KI-Disclosure Enforcement | epic-05 | M | P0 | DRAFT |
| TCK-019 | Disclosure-Miss Alert (≤0.1%) | epic-05 | S | P0 | DRAFT |
| TCK-020 | Telephony Gateway (Twilio/Vonage) | epic-03 | L | P0 | DRAFT |
| TCK-021 | STT/TTS Integration (Deepgram/ElevenLabs) | epic-03 | L | P0 | DRAFT |
| TCK-022 | Orchestrator State Machine | epic-03 | L | P0 | DRAFT |
| TCK-023 | Calendar Integration (Google) | epic-04 | M | P0 | DRAFT |
| TCK-024 | Calendar Integration (Microsoft) | epic-04 | M | P0 | DRAFT |

---

## TCK-018: KI-Disclosure Enforcement

### Description
Implement DISCLOSURE phase in Orchestrator to enforce mandatory AI disclosure announcement before qualification dialog (CR-003: 100% coverage).

### Acceptance Criteria
- **AC-05-2** (epic-05): KI-Disclosure vor Dialog (100%)
  - Given Call status = CONNECTED
  - When Orchestrator Phase = DISCLOSURE
  - Then TTS plays Disclosure announcement
  - And POST /calls/{id}/disclosure sets disclosureFlag=true
  - And Phase switches to QUALIFICATION only after

### Technical Notes
- **State Machine:** Add DISCLOSURE phase between CONNECTED and QUALIFICATION
- **TTS Integration:** Play pre-cached disclosure phrase from S3 (ADR-003: TTS Phrase Caching)
- **Event Store:** Emit `DISCLOSURE_GIVEN` event with `disclosureFlag=true` and `disclosure_given_ts`
- **Fallback:** If TTS fails, use IVR recording as backup

### Dependencies
- TCK-022 (Orchestrator State Machine)
- TCK-021 (TTS Integration)
- Event Store migration (001_event_store.sql)

### Definition of Done
- [ ] DISCLOSURE phase implemented in Orchestrator state machine
- [ ] TTS disclosure phrase pre-cached (warmup job)
- [ ] `POST /calls/{call_id}/disclosure` endpoint functional
- [ ] `DISCLOSURE_GIVEN` event emitted to Event Store
- [ ] `disclosureFlag` field populated for all CONNECTED calls
- [ ] Unit tests: State transition CONNECTED → DISCLOSURE → QUALIFICATION
- [ ] Integration tests: Mock TTS, verify disclosureFlag=true
- [ ] Metric: `disclosure_coverage_ratio` (Target: 1.0)

### Estimate
**Size:** M (3-5 days)

---

## TCK-019: Disclosure-Miss Alert (≤0.1%)

### Description
Daily compliance audit to detect and alert on disclosure coverage violations (CR-003: ≤0.1% miss rate triggers PagerDuty alert).

### Acceptance Criteria
- **AC-05-5** (epic-05): Disclosure-Miss Alert (≤0.1%)
  - Given 1000 Calls in last 24h with outcome != DNC_BLOCKED
  - When 2 Calls have disclosureFlag=false (0.2%)
  - Then Daily Audit triggers PagerDuty Alert
  - And Alert text: "Disclosure-Miss Rate 0.20% > Threshold 0.10%"

### Technical Notes
- **Prometheus Alert:** `DisclosureMissRateExceeded` rule (monitoring/prometheus/alerts.yml)
- **SQL Audit:** Daily cron job runs tests/sql/audit_daily.sql (CR-003 section)
- **Grafana Dashboard:** Panel for 7-day miss rate trend (monitoring/grafana/dashboards/compliance.json)

### Dependencies
- TCK-018 (Disclosure enforcement must be active)
- Prometheus + Grafana setup
- PagerDuty integration

### Definition of Done
- [ ] Prometheus alert rule deployed: `DisclosureMissRateExceeded` (threshold 0.001)
- [ ] Grafana dashboard panel: "Disclosure Miss Rate (7d Trend)"
- [ ] PagerDuty alert triggered on >0.1% violation
- [ ] Daily SQL audit query validated (tests/sql/audit_daily.sql CR-003)
- [ ] Runbook created: docs/runbooks/disclosure-miss-remediation.md
- [ ] Alert tested with 2/1000 synthetic violations

### Estimate
**Size:** S (1-2 days)

---

## TCK-020: Telephony Gateway (Twilio/Vonage)

### Description
Implement multi-provider telephony gateway with normalized call states, health-check-based failover, and webhook handling (ADR-001).

### Acceptance Criteria
- **epic-03 ACs:**
  - AC-03-1: DNC-Check vor Dial (100%)
  - AC-03-2: Disclosure-Broadcast (orchestriert von TCK-018)
  - AC-03-3: Duplex-Audio-Stream (RTP → WS Bridge für STT)

### Technical Notes
- **Providers:** Twilio Primary (SIP Trunking), Vonage Secondary (DACH focus)
- **Normalized States:** INITIATED → RINGING → CONNECTED → COMPLETED
- **Health-Check:** GET /health every 30s, failover on 2 consecutive fails
- **Webhooks:** Twilio (`initiated/ringing/answered/completed`) → Vonage (`started/answered`) normalization
- **Metrics:** `telephony_provider_failover_total{from, to}`, `call_setup_latency_seconds`

### Dependencies
- ADR-001 (Multi-Provider Telephony Redundancy)
- DNC Manager API (GET /dnc/check)

### Definition of Done
- [ ] Twilio adapter: dial(), hangup(), webhook normalization
- [ ] Vonage adapter: dial(), hangup(), webhook normalization
- [ ] Health-check cron job (30s interval)
- [ ] Failover logic: Twilio → Vonage on 2 fails
- [ ] Prometheus metrics: `telephony_provider_failover_total`, `call_setup_latency_seconds`
- [ ] Unit tests: Adapter normalization (Twilio/Vonage webhooks)
- [ ] Integration tests: Failover simulation (mock health-check failures)
- [ ] E2E test: 50 calls with random provider failures (SLO: <10s failover, NFR-003)

### Estimate
**Size:** L (5-8 days)

---

## TCK-021: STT/TTS Integration (Deepgram/ElevenLabs)

### Description
Implement real-time STT (Deepgram Nova-2) and TTS (ElevenLabs Turbo-v2) with S3-based phrase caching, normalization, and latency monitoring (ADR-002, ADR-003).

### Acceptance Criteria
- **epic-03 ACs:**
  - AC-03-4: RAG-Antworten zitieren Quellen (max. 2)
  - AC-03-5: Latency P95 <2.5s E2E (STT 0.5s + LLM 1.0s + TTS 0.6s)

### Technical Notes
- **STT:** Deepgram Nova-2 WebSocket (Interim + Final transcripts), P95 <500ms
- **TTS:** ElevenLabs Turbo-v2 with S3 cache (SHA-256 keys, 90-day TTL), P95 <50ms cache-hit
- **Normalization:** Both STT providers (Deepgram/Google) → unified `{type: STT_INTERIM|STT_FINAL, text, confidence, ts, provider}`
- **Pre-Warm:** Top-20 static phrases cached at service startup (Init-Container)

### Dependencies
- ADR-002 (Multi-Provider STT Routing)
- ADR-003 (TTS Phrase Caching)
- S3 bucket: `autocalyst-tts-cache`

### Definition of Done
- [ ] Deepgram WebSocket adapter (STT_INTERIM/FINAL frames)
- [ ] Google Speech-to-Text gRPC adapter (tenant-override option)
- [ ] ElevenLabs TTS with S3 cache layer (SHA-256 key generation)
- [ ] Google TTS fallback (static phrases only, when ElevenLabs down)
- [ ] Pre-warm job: Cache top-20 phrases (tts_static_phrases.yaml)
- [ ] Prometheus metrics: `stt_provider_latency_seconds_p95`, `tts_cache_hit_ratio`, `tts_synthesis_latency_seconds`
- [ ] Unit tests: STT normalization, TTS cache key generation
- [ ] Integration tests: Mock providers, verify latency targets
- [ ] E2E test: 50 calls, measure STT P95 <800ms, TTS P95 <600ms (NFR-001)

### Estimate
**Size:** L (5-8 days)

---

## TCK-022: Orchestrator State Machine

### Description
Implement core Orchestrator with 7-phase state machine (INIT → DISCLOSURE → QUALIFICATION → CONFIRMATION → BOOKING/HANDOVER → WRAPUP), LLM integration, and Redis-based context management.

### Acceptance Criteria
- **epic-03 ACs:**
  - AC-03-1: DNC-Check vor Dial (calls Telephony Gateway)
  - AC-03-2: Disclosure-Broadcast (DISCLOSURE phase)
  - AC-03-3: Duplex-Audio-Stream (STT↔LLM↔TTS loop in QUALIFICATION)

### Technical Notes
- **State Machine:** 7 phases with explicit transitions (see component-orchestrator.md:2)
- **LLM Integration:** GPT-4-Turbo with Few-Shot prompts (ADR-004), RAG via Pinecone (Top-2 retrieval)
- **Context Management:** Redis key `call:{call_id}` → `{phase, transcript[], disclosure_given, timers}` (TTL 3600s)
- **Opt-Out Detection:** GPT-4 Function-Calling (`detect_opt_out(text) -> {intent: bool, confidence: float}`)

### Dependencies
- TCK-020 (Telephony Gateway)
- TCK-021 (STT/TTS)
- TCK-018 (Disclosure phase logic)
- ADR-004 (LLM Prompt Engineering)
- Pinecone Vector DB (RAG knowledge base)

### Definition of Done
- [ ] State machine implemented: 7 phases with transition guards
- [ ] REST API: `POST /calls/start`, `POST /calls/{id}/disclosure`, `POST /calls/{id}/booking`, `POST /calls/{id}/complete`
- [ ] LLM integration: GPT-4-Turbo with prompt templates (prompts/qualification.jinja2, prompts/booking.jinja2)
- [ ] RAG integration: Pinecone Top-2 retrieval (Cosine Similarity >0.7)
- [ ] Opt-Out intent detection: Function-Calling (confidence ≥0.8 → trigger)
- [ ] Redis context persistence: TTL 3600s
- [ ] Event emission: `CALL_INITIATED`, `CALL_CONNECTED`, `DISCLOSURE_GIVEN`, `CALL_OUTCOME`
- [ ] Unit tests: State transitions, LLM prompt rendering
- [ ] Integration tests: End-to-end flow INIT → WRAPUP (mock STT/TTS/LLM)
- [ ] E2E test: 20 calls with real LLM, verify RAG citations (max 2 sources)

### Estimate
**Size:** L (8-10 days)

---

## TCK-023: Calendar Integration (Google)

### Description
Implement Google Calendar OAuth2, slot retrieval (≥48h filter), booking with ICS fallback, and webhook handling for event tracking (ADR-005).

### Acceptance Criteria
- **epic-04 ACs:**
  - AC-04-1: Slots respektieren 48h-Rule
  - AC-04-2: Booking erstellt Kalender-Event + ICS ≤60s
  - AC-04-3: <48h nur mit Override + Consent
  - AC-04-4: API-Down → ICS-Fallback

### Technical Notes
- **OAuth2:** Google Calendar API v3 (Scopes: `calendar.events`, `calendar.freebusy`)
- **48h-Rule:** Server-side validation: `(slot_start - T(Booking) >= INTERVAL '48 hours')` OR `(overrideFlag=true AND consentDocumented=true)`
- **ICS Fallback:** On API timeout (5s) → generate `.ics` (RFC 5545) → SMTP → `BOOKED_PENDING_SYNC`
- **Webhooks:** Push Notifications (`POST /callbacks/google/calendar`) → `T(EventCreated)`, `T(EventAccepted)`

### Dependencies
- ADR-005 (Calendar Integration Strategy)
- SMTP Gateway (ICS delivery)
- PostgreSQL: calendar_tokens table (003_calendar_tokens.sql)

### Definition of Done
- [ ] OAuth2 flow: `/oauth/authorize` → Consent Screen → Callback → Token storage (encrypted)
- [ ] API: `GET /calendar/slots` (≥48h filter), `POST /calendar/book`, `POST /calendar/send_ics`
- [ ] 48h-Rule validation: Server-side check with override logic
- [ ] ICS fallback: RFC 5545 compliant `.ics` generation → SMTP
- [ ] Background sync job: Retry `events.insert` for `BOOKED_PENDING_SYNC` (Cron 5min, Backoff 1/5/15 min)
- [ ] Webhook endpoint: `/callbacks/google/calendar` → emit `EVENT_CREATED`, `EVENT_ACCEPTED`
- [ ] Token refresh: Auto-refresh (Cron 1h), Alert on 2 failures
- [ ] Prometheus metrics: `calendar_booking_success_rate`, `calendar_ics_fallback_total`, `calendar_48h_violations_total`
- [ ] Unit tests: 48h validation, ICS generation
- [ ] Integration tests: Mock Google API, simulate API-down fallback
- [ ] E2E test: 50 bookings (≥95% success, ICS P95 ≤60s, NFR-005)

### Estimate
**Size:** M (5-7 days)

---

## TCK-024: Calendar Integration (Microsoft)

### Description
Implement Microsoft Graph API (Outlook Calendar) with same OAuth2, slot retrieval, booking, and webhook logic as TCK-023.

### Acceptance Criteria
- Same as TCK-023 but for Microsoft provider

### Technical Notes
- **OAuth2:** Microsoft Graph API (Scopes: `Calendars.ReadWrite`)
- **Provider:** `provider="microsoft"` in events, calendar_tokens
- **Webhooks:** Subscriptions (`POST /callbacks/microsoft/calendar`) → `T(EventCreated)`, `T(EventAccepted)`
- **Reuse:** 80% code overlap with TCK-023 (shared adapter interface)

### Dependencies
- TCK-023 (Google Calendar integration as template)
- ADR-005 (Dual-Provider strategy)

### Definition of Done
- [ ] OAuth2 flow: Microsoft Graph consent → Token storage
- [ ] API: Same endpoints as TCK-023 with `provider=microsoft` parameter
- [ ] Webhook endpoint: `/callbacks/microsoft/calendar` → event normalization
- [ ] Token refresh: Auto-refresh via Graph API (Cron 1h)
- [ ] ICS fallback: Same logic as Google
- [ ] Prometheus metrics: Same as TCK-023 with `{provider="microsoft"}` label
- [ ] Unit tests: Microsoft-specific webhook payload normalization
- [ ] Integration tests: Mock Graph API
- [ ] E2E test: 50 bookings via Microsoft (≥95% success)

### Estimate
**Size:** M (3-5 days, reuses TCK-023 infrastructure)

---

## Implementation Order (Critical Path)

1. **Parallel Track A (Voice Pipeline):**
   - TCK-020 (Telephony) → TCK-021 (STT/TTS) → TCK-022 (Orchestrator) → TCK-018 (Disclosure) → TCK-019 (Alert)

2. **Parallel Track B (Calendar):**
   - TCK-023 (Google) → TCK-024 (Microsoft)

**Suggested Sprints:**
- Sprint 1 (2 weeks): TCK-020 + TCK-023 (foundation)
- Sprint 2 (2 weeks): TCK-021 + TCK-022 (core pipeline)
- Sprint 3 (1 week): TCK-018 + TCK-019 + TCK-024 (compliance + Microsoft)

---

## Risk Register

| Risk | Impact | Mitigation |
|------|--------|------------|
| Deepgram latency >800ms | High | ADR-002: No auto-failover to Google (quality > uptime) |
| ElevenLabs API down | Medium | ADR-003: Google TTS fallback for static phrases |
| OAuth token refresh failures | High | Auto-refresh with backoff, PagerDuty alert at 2 fails |
| LLM prompt drift | Medium | ADR-004: A/B testing, weekly review of prompt variations |
| 48h-Rule bypass attempts | Critical | Server-side validation, daily audit (CR-004), Alert at >2% |

---

## Metrics Dashboard (Grafana)

**Key Panels:**
1. Disclosure Coverage (24h) - Target: 100%
2. 48h Compliance (24h) - Target: ≥98%
3. Booking Success Rate (7d) - Target: ≥95%
4. Opt-Out Propagation P95 (7d) - Target: <300s
5. STT/TTS Latency P95 (24h) - Target: STT <800ms, TTS <600ms

**URL:** http://grafana.autocalyst.internal/d/autocalyst-compliance

---

**Total Estimate:** 28-40 days (6-8 weeks with 2 engineers)
**Priority Order:** TCK-020 → TCK-021 → TCK-022 → TCK-018 → TCK-019 → TCK-023 → TCK-024
