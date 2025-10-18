# Autocalyst — Implementation Plan (DRAFT v0.1)

**Status:** DRAFT – Not Final
**Date:** 2025-10-18
**Sources:** `docs/prd.md v0.2 (FINAL)`, `docs/architecture.md v0.2 (FINAL)`, `docs/tech-spec.md v0.2 (FINAL)`

---

## 1. Workstreams & Epics (PRD-Traceability)

### E-001: Orchestrator & Conversation AI
**Mapped Requirements:**
- FR-002 (Outbound call orchestration)
- FR-005 (Conversation script Prio 1–3)
- FR-007 (KI-Disclosure 100%)
- NFR-002 (Orchestrator latency P50<1s, P95<1.5s, P99<2.5s)

**Deliverables:**
- Orchestrator Engine API (WebSocket + REST)
- LLM integration (OpenAI GPT-4 / Claude-3.5-Sonnet)
- Script-guided dialogue (pain points, objection handling)
- KI-Disclosure enforcement (100% coverage)

---

### E-002: Telephony & Provider Routing
**Mapped Requirements:**
- FR-004 (Call-Pacing/Rate-Limits)
- FR-005 (Multi-Provider-Failover)
- ADR-001 (Multi-Provider Telephony Redundancy: Twilio + Vonage)
- ADR-002 (Multi-Provider STT Routing)
- ADR-003 (TTS Phrase Caching)
- ADR-004 (LLM Prompt Engineering vs. Fine-Tuning)

**Deliverables:**
- Telephony Gateway (Twilio primary, Vonage fallback)
- Circuit Breaker (3 failures → failover)
- Health Probes (30s interval)
- SIP/WebRTC trunk integration

---

### E-003: DNC & Opt-Out Pipeline
**Mapped Requirements:**
- FR-006 (DNC-Check 100% coverage)
- FR-009 (Opt-out detection)
- CR-001 (Opt-Out-Processing-Latency P95 <5 min)
- CR-002 (Opt-Out-Fehlgriffe ≤0.5%)
- NFR-004 (Opt-out propagation latency P95 <5 min)

**Deliverables:**
- DNC List Manager (Redis cache + PostgreSQL)
- Pre-call DNC check (100% coverage)
- Real-time opt-out detection (LLM)
- Cache invalidation <5 min P95
- Opt-out propagation SLO tracking

---

### E-004: Calendar Integration
**Mapped Requirements:**
- FR-009 (Terminbuchung ≥48h Lead-Time)
- FR-010 (Kalender-Integration Google/Microsoft)
- FR-011 (Reminder T-24h, T-2h)
- CR-004 (48h Lead-Time-Compliance ≥98%)
- KPI-Events: T(IcsDelivered), T(EventCreated), T(EventAccepted)

**Deliverables:**
- Calendar Integration API (Google Calendar, Microsoft Outlook OAuth2)
- 48h Lead-Time enforcement (≥98% compliance)
- ICS delivery (E-Mail binnen 60s)
- Event creation (binnen 30s nach T(Booking))
- Reminder scheduler (T-24h E-Mail, T-2h SMS optional)
- KPI tracking: Kalender-Buchungserfolg ≥95%, Kalender-Annahme ≥85%

---

### E-005: Event Store & Analytics
**Mapped Requirements:**
- FR-008 (Call outcome logging)
- FR-011 (Dashboard: outcomes, conversion, trends)
- NFR-006 (Audit trail retention 13 months)
- NFR-011 (Audit-Trail-Vollständigkeit 100%)

**Deliverables:**
- Event Store API (PostgreSQL append-only)
- Event Schema v1 implementation (8 outcome tokens, no wildcards)
- Retention policy (13 months)
- Dashboard (North Star + 4 Guardrails)
- Live KPIs (täglich): 48h-Kontakt, Opt-Out-Fehlgriffe, Invalid-Number-Rate, Durchsatz
- Wöchentlich: North Star (Meetings/1.000 Leads), Terminrate, No-Show, Handover-Conversion
- Monatlich: ARR, CAC, LTV, Payback, Gross Margin, Churn

---

### E-006: Scheduler & Retry Logic
**Mapped Requirements:**
- FR-001 (Lead ingestion via CSV/API)
- FR-002 (Retry-Logik: 3 Attempts)
- FR-003 (Zeitfenster & Feiertage DE)
- CR-006 (Business-hours clock 08:00–18:00 Mon–Fri)

**Deliverables:**
- Campaign Scheduler API
- CSV/XLSX upload (max 50k rows, 10 MB)
- Lead validation (phone format DE, PLZ 5-stellig)
- Dedupe (phone_number + company)
- Retry cadence: Attempt 1→2 = T+3–4h (±15m), Attempt 2→3 = T+48h (±15m)
- Business-Hours Gate (08:00–18:00 Mon–Fri, Lead-lokal CET/CEST)
- Feiertage DE (bundeslandspezifisch: PLZ→Bundesland, z. B. 80xxx→Bayern)
- Max 3 attempts enforcement

---

### E-007: Security & Privacy
**Mapped Requirements:**
- NFR-005 (PII encryption AES-256, TLS 1.3+)
- NFR-007 (Multi-tenant isolation: RLS)
- NFR-008 (Multi-Tenant-Isolation)
- NFR-009 (Daten-Verschlüsselung)
- NFR-010 (DPA obligatorisch)
- CR-005 (GDPR compliance: Art. 15/17/21)

**Deliverables:**
- RLS policies (PostgreSQL row-level security)
- PII encryption at rest (AES-256)
- PII encryption in transit (TLS 1.3)
- Secrets rotation (90 days)
- DPA-Gate (Onboarding flow)
- GDPR APIs: Right to Access (Art. 15), Right to Erasure (Art. 17), Right to Object (Art. 21)
- Penetration test (pre-launch)

---

### E-008: Observability & SLOs
**Mapped Requirements:**
- NFR-001 (STT latency P95 <500ms, P99 <700ms)
- NFR-002 (Orchestrator latency P50 <1s, P95 <1.5s, P99 <2.5s)
- NFR-003 (Uptime SLA 99.5% monthly; SLO 99.0% rolling 7-day)
- NFR-004 (Opt-out propagation latency P95 <5 min)

**Deliverables:**
- Prometheus metrics (STT, Orchestrator, DNC, Calendar, Telephony)
- Grafana dashboards (Latency P50/P95/P99, Uptime, Error Budget)
- SLO alerts (Alertmanager)
- Distributed tracing (Jaeger/Zipkin)
- Structured logging (JSON)
- Error budget tracking (99.0% rolling 7-day)

---

### E-009: Warm-Handover Flow
**Mapped Requirements:**
- FR-010 (Warm-handover support)
- FR-012 (Warm-Handover bei Unsicherheit)
- NFR-004 (Warm-Handover-SLA P90 ≤10 Min)
- ADR-006 (Handover als Flag, kein neues Outcome)

**Deliverables:**
- Handover trigger logic (Confidence <0.6 OR Lead-Wunsch)
- Dealer availability check
- Call bridging (customer ↔ dealer)
- handoverStatus flag implementation ('NONE', 'REQUESTED', 'HANDOVER_ACCEPTED', 'FAILED')
- SLA tracking: P90 ≤10 Min (Business-Hours Mo–Fr 08:00–18:00)
- Handover-Conversion tracking (>50% target)

---

### E-010: Cost Controls & Monitoring
**Mapped Requirements:**
- ADR-009 (Cost Model & Provider Hedging)
- Appendix B (Cost Model MVP)

**Deliverables:**
- Cost tracking per tenant (Dial + LLM + TTS + STT + Telephony)
- Cost dashboard (real-time)
- Guardrail 3: Cost-per-Meeting 50–70€ (alert if >80€ or +20% WoW)
- Provider hedging (multi-provider for STT/LLM/Telephony)
- Cost optimization: Prompt/Turn-Reduktion, STT/TTS-Wechsel

---

## 2. Milestones & Sprints (M0–M6, 14 Wochen)

### M0: Foundation (Woche 1–2)
**Goal:** Repo/Scaffold, Event-Schema v1, DNC-Minimum, CI

**Deliverables:**
- Git repo setup (monorepo vs. microservices)
- DB schema (events, leads, dnc_list, handovers, calendars)
- Event Schema v1 implementation (8 outcome tokens, NO wildcards)
- DNC List Manager skeleton (Redis + PostgreSQL)
- CI/CD pipeline (GitHub Actions / GitLab CI)
- Docker Compose dev environment

**Exit Criteria:**
- Event Store API: emit + query events
- DNC check API: add + check phone_number
- CI pipeline: lint + test + build
- DB migrations runnable

---

### M1: Telephony + STT/TTS + Orchestrator Skeleton (Woche 3–4)
**Goal:** Voice pipeline functional (Primary providers)

**Deliverables:**
- Telephony Gateway (Twilio primary)
- STT Service (Deepgram primary)
- TTS Service (ElevenLabs primary)
- Orchestrator Engine (WebSocket + REST skeleton)
- Basic call flow: dial → STT → LLM → TTS → hangup
- Basic metrics (Prometheus)

**Exit Criteria:**
- End-to-end call: dial DE number → play TTS → receive STT transcript
- STT latency P95 <500ms (measured)
- Orchestrator latency P50 <1s (measured)
- No production traffic yet (dev/test only)

---

### M2: Retry + Calendar ICS + Disclosure (Woche 5–6)
**Goal:** Retry logic functional, Calendar ICS delivery ≥95%, KI-Disclosure 100%

**Deliverables:**
- Retry flow: Attempt 1→2 (T+3–4h), Attempt 2→3 (T+48h)
- Business-Hours Gate (08:00–18:00 Mon–Fri, Lead-lokal)
- Feiertage DE mapping (PLZ→Bundesland)
- Calendar Integration: ICS delivery per E-Mail
- KI-Disclosure enforcement (every CONNECTED call)
- Disclosure-Miss alert (if >0.1%)

**Exit Criteria:**
- Retry cadence: measured T+3–4h ±15m (Attempt 1→2), T+48h ±15m (Attempt 2→3)
- Business-Hours compliance: 100% (no calls outside 08:00–18:00 Mon–Fri)
- Calendar ICS delivery: ≥95% (T(IcsDelivered) IS NOT NULL)
- KI-Disclosure: 100% (disclosureFlag=true for all CONNECTED calls)

---

### M3: Booking ≥48h + Handover ACCEPTED-Flow (Woche 7–8)
**Goal:** 48h Lead-Time ≥98%, Handover SLA P90 ≤10 Min

**Deliverables:**
- Calendar Integration: OAuth2 (Google Calendar, Microsoft Outlook)
- 48h Lead-Time enforcement (≥98% compliance)
- Exception handling (<48h with override_flag + consent_documented)
- Warm-Handover flow (handoverStatus='HANDOVER_ACCEPTED')
- Dealer availability check
- SLA tracking (P90 ≤10 Min Business-Hours)

**Exit Criteria:**
- T(EventCreated) binnen 30s nach T(Booking) ≥95%
- 48h Lead-Time compliance ≥98%
- Exception rate ≤2% (bookings <48h with override_flag=true AND consent_documented=true)
- Handover SLA P90 ≤10 Min (Business-Hours)
- Handover-Conversion >50%

---

### M4: Observability/SLOs + Opt-Out-Latency + Cost Dashboards (Woche 9–10)
**Goal:** Full observability, Opt-Out P95 <5 min, Cost tracking live

**Deliverables:**
- Prometheus + Grafana dashboards (all NFRs)
- SLO alerts (STT P95, Orchestrator P95, Uptime 99.0% rolling 7d, Opt-Out P95)
- Opt-Out propagation: P95 <5 min (Redis cache invalidation)
- Cost tracking per tenant (real-time)
- Cost dashboard (Guardrail 3: Cost-per-Meeting 50–70€)
- Error budget tracking (99.0% SLO)

**Exit Criteria:**
- Opt-Out propagation latency P95 <5 min (measured)
- STT latency P95 <500ms, P99 <700ms (alerting live)
- Orchestrator latency P50 <1s, P95 <1.5s, P99 <2.5s (alerting live)
- Uptime SLO 99.0% rolling 7-day (alerting live)
- Cost-per-Meeting dashboard live

---

### M5: Hardening + Load ≥2k Leads/Day/Tenant (Woche 11–12)
**Goal:** Production-ready hardening, Load testing, Uptime SLO ≥99.0%

**Deliverables:**
- Multi-Provider failover (Twilio + Vonage)
- Circuit Breaker (3 failures → failover)
- Health probes (Twilio, Vonage, Deepgram, OpenAI)
- Load testing (2k Leads/Day/Tenant)
- Horizontal scaling (Orchestrator, Lead Queue Manager)
- DPA-Gate enforcement (Onboarding flow)
- GDPR APIs (Art. 15/17/21)

**Exit Criteria:**
- Throughput ≥2k Leads/Day/Tenant (NFR-007)
- Uptime SLO ≥99.0% rolling 7-day (measured)
- Circuit Breaker tested (manual failover + auto-recovery)
- DPA-Gate: 100% tenants have signed DPA before Go-Live
- GDPR APIs tested (access, erasure, object)

---

### M6: Scale ≥10k Leads/Day/Tenant + Go-Live Readiness (Woche 13–14)
**Goal:** Scale target, Security audit, Go-Live approval

**Deliverables:**
- Load testing (10k Leads/Day/Tenant)
- Horizontal scaling (Kubernetes HPA)
- Security audit (Penetration test, GDPR compliance review)
- Performance tuning (DB indexes, cache optimization)
- Documentation (API docs, runbooks, incident response)
- Go-Live checklist (all Acceptance Gates)

**Exit Criteria:**
- Throughput ≥10k Leads/Day/Tenant (NFR-007 @M6 target)
- Security audit: 0 critical findings
- Uptime SLA 99.5% monthly (projected)
- All Acceptance Gates (§8) met
- Go-Live approval from Product/Arch/Security

---

## 3. Deliverables je Workstream (DoD + Exit Criteria)

### E-001: Orchestrator & Conversation AI
**Definition of Done (DoD):**
- [ ] Orchestrator Engine API (WebSocket + REST) deployed
- [ ] LLM integration (OpenAI GPT-4 / Claude-3.5-Sonnet) functional
- [ ] Script-guided dialogue (pain points Prio 1–3) implemented
- [ ] KI-Disclosure enforcement (100% coverage) verified
- [ ] NFR-002 met: Orchestrator latency P50<1s, P95<1.5s, P99<2.5s

**Exit Criteria:**
- Orchestrator latency P50 <1s, P95 <1.5s, P99 <2.5s (measured over 1000 calls)
- KI-Disclosure: `COUNT(disclosureFlag=true) / COUNT(outcome IN ['CONNECTED_QUALIFIED_BOOKED','CONNECTED_DISQUALIFIED','CONNECTED_QUALIFIED_CALLBACK']) = 100%`
- Script adherence: ≥95% calls follow Prio 1–3 pain points sequence

---

### E-002: Telephony & Provider Routing
**Definition of Done (DoD):**
- [ ] Telephony Gateway (Twilio primary, Vonage fallback) deployed
- [ ] Circuit Breaker (3 failures → failover) tested
- [ ] Health Probes (30s interval) running
- [ ] SIP/WebRTC trunk integration functional

**Exit Criteria:**
- Multi-Provider failover tested (manual + auto)
- Circuit Breaker: 3 consecutive failures → switch provider (measured <60s failover)
- Health probes: 0 false positives over 7 days
- Call success rate ≥95% (excluding NO_ANSWER/VOICEMAIL)

---

### E-003: DNC & Opt-Out Pipeline
**Definition of Done (DoD):**
- [ ] DNC List Manager (Redis cache + PostgreSQL) deployed
- [ ] Pre-call DNC check (100% coverage) enforced
- [ ] Real-time opt-out detection (LLM) functional
- [ ] Cache invalidation <5 min P95 verified
- [ ] NFR-004 met: Opt-out propagation latency P95 <5 min

**Exit Criteria:**
- DNC check coverage: `COUNT(dncCheckTs IS NOT NULL AND dncCheckTs < T(CallStart)) / COUNT(Dial Attempts) = 100%`
- Opt-Out propagation latency P95 <5 min (measured over 100 opt-outs)
- Opt-Out-Fehlgriffe ≤0.5% (CR-002)
- Redis cache hit rate ≥95%

---

### E-004: Calendar Integration
**Definition of Done (DoD):**
- [ ] Calendar Integration API (Google Calendar, Microsoft Outlook OAuth2) deployed
- [ ] 48h Lead-Time enforcement (≥98% compliance) verified
- [ ] ICS delivery (E-Mail binnen 60s) tested
- [ ] Event creation (binnen 30s nach T(Booking)) verified
- [ ] Reminder scheduler (T-24h E-Mail, T-2h SMS) functional
- [ ] KPI tracking: T(IcsDelivered), T(EventCreated), T(EventAccepted) implemented

**Exit Criteria:**
- Kalender-Buchungserfolg: `COUNT(T(EventCreated) IS NOT NULL) / COUNT(CONNECTED_QUALIFIED_BOOKED) ≥ 95%`
- Kalender-Annahme: `COUNT(T(EventAccepted) IS NOT NULL binnen 24h) / COUNT(T(EventCreated)) ≥ 85%`
- 48h Lead-Time compliance: `COUNT(Appointments ≥48h WHERE overrideFlag=false) / COUNT(Appointments) ≥ 98%`
- Exception rate: `COUNT(Appointments <48h WITH overrideFlag=true AND consentDocumented=true) / COUNT(Appointments) ≤ 2%`

---

### E-005: Event Store & Analytics
**Definition of Done (DoD):**
- [ ] Event Store API (PostgreSQL append-only) deployed
- [ ] Event Schema v1 (8 outcome tokens, no wildcards) implemented
- [ ] Retention policy (13 months) automated
- [ ] Dashboard (North Star + 4 Guardrails) live
- [ ] NFR-006 met: Audit trail retention 13 months

**Exit Criteria:**
- Event-Vollständigkeit: `COUNT(Events logged) / COUNT(Events expected) = 100%` (NFR-011)
- Retention: Events older than 13 months anonymized/soft-deleted
- Dashboard refresh latency <5 min (P95)
- North Star visible: Meetings/1.000 Leads (14d rolling)
- Guardrails 1–4 visible: 48h-Kontakt, No-Show, Cost-per-Meeting, Opt-Out-Fehlgriffe

---

### E-006: Scheduler & Retry Logic
**Definition of Done (DoD):**
- [ ] Campaign Scheduler API deployed
- [ ] CSV/XLSX upload (max 50k rows, 10 MB) functional
- [ ] Lead validation (phone format DE, PLZ 5-stellig) tested
- [ ] Dedupe (phone_number + company) verified
- [ ] Retry cadence (T+3–4h, T+48h) implemented
- [ ] Business-Hours Gate (08:00–18:00 Mon–Fri) enforced
- [ ] Feiertage DE (PLZ→Bundesland) integrated

**Exit Criteria:**
- Retry cadence: Attempt 1→2 measured T+3–4h ±15m (100% compliance)
- Retry cadence: Attempt 2→3 measured T+48h ±15m (100% compliance)
- Business-Hours compliance: `COUNT(Calls outside 08:00–18:00 Mon–Fri) = 0` (CR-006)
- Feiertage compliance: `COUNT(Calls on public holidays) = 0`
- CSV upload success rate ≥90% (valid leads / uploaded rows)

---

### E-007: Security & Privacy
**Definition of Done (DoD):**
- [ ] RLS policies (PostgreSQL) deployed
- [ ] PII encryption at rest (AES-256) verified
- [ ] PII encryption in transit (TLS 1.3) verified
- [ ] Secrets rotation (90 days) automated
- [ ] DPA-Gate (Onboarding flow) enforced
- [ ] GDPR APIs (Art. 15/17/21) functional

**Exit Criteria:**
- RLS: Penetration test confirms 0 cross-tenant data leaks
- Encryption: Audit confirms AES-256 at rest, TLS 1.3 in transit
- Secrets rotation: 90-day policy verified (cron job + alerts)
- DPA-Gate: `COUNT(Tenants with signed DPA) / COUNT(Active Tenants) = 100%`
- GDPR APIs tested: Right to Access, Right to Erasure, Right to Object

---

### E-008: Observability & SLOs
**Definition of Done (DoD):**
- [ ] Prometheus metrics (all NFRs) instrumented
- [ ] Grafana dashboards (Latency, Uptime, Error Budget) deployed
- [ ] SLO alerts (Alertmanager) configured
- [ ] Distributed tracing (Jaeger/Zipkin) functional
- [ ] Structured logging (JSON) enforced

**Exit Criteria:**
- NFR-001: STT latency P95 <500ms, P99 <700ms (alert if exceeded)
- NFR-002: Orchestrator latency P50 <1s, P95 <1.5s, P99 <2.5s (alert if exceeded)
- NFR-003: Uptime SLO 99.0% rolling 7-day (alert if <99.0%)
- NFR-004: Opt-Out propagation P95 <5 min (alert if >5 min)
- Error budget: Burn rate alert (if >50% consumed in <3 days)

---

### E-009: Warm-Handover Flow
**Definition of Done (DoD):**
- [ ] Handover trigger logic (Confidence <0.6 OR Lead-Wunsch) implemented
- [ ] Dealer availability check functional
- [ ] Call bridging (customer ↔ dealer) tested
- [ ] handoverStatus flag ('NONE', 'REQUESTED', 'HANDOVER_ACCEPTED', 'FAILED') implemented
- [ ] SLA tracking (P90 ≤10 Min Business-Hours) verified

**Exit Criteria:**
- Handover SLA: `PERCENTILE(T(Handover-Request) → T(Human-Contact), 90) ≤ 10 Min` (Business-Hours Mo–Fr 08:00–18:00)
- Handover-Conversion: `COUNT(Handover → Meeting) / COUNT(HANDOVER_ACCEPTED) > 50%`
- handoverStatus accuracy: 100% (no CONNECTED_QUALIFIED_HANDOVER outcome token, only flag)

---

### E-010: Cost Controls & Monitoring
**Definition of Done (DoD):**
- [ ] Cost tracking per tenant (Dial + LLM + TTS + STT + Telephony) implemented
- [ ] Cost dashboard (real-time) deployed
- [ ] Guardrail 3: Cost-per-Meeting 50–70€ (alert if >80€ or +20% WoW) configured
- [ ] Provider hedging (multi-provider for STT/LLM/Telephony) enabled

**Exit Criteria:**
- Cost tracking accuracy: ±5% (manual spot-check vs. provider invoices)
- Cost-per-Meeting: 50–70€ (measured over 100 meetings)
- Alert tested: Cost >80€ triggers PagerDuty
- Provider hedging: Primary + Fallback tested for each service (STT/LLM/Telephony)

---

## 4. Ticket Seeds (Backlog, 40 Tickets)

### Sprint 1 (M0: Foundation, Woche 1–2)

**TCK-001: Setup Git Repo & Monorepo Structure**
- **Description:** Initialize Git repo, choose monorepo vs. microservices, setup folder structure
- **References:** M0
- **Effort:** S (1–2 days)
- **Owner:** DevOps Lead

**TCK-002: DB Schema Implementation (events, leads, dnc_list, handovers, calendars)**
- **Description:** Create PostgreSQL schema (5 tables), indexes, RLS policies
- **References:** Tech Spec §3, NFR-007
- **Effort:** M (3–5 days)
- **Owner:** Backend Engineer

**TCK-003: Event Store API (emit + query)**
- **Description:** REST API for emit_event, query_events (Event Schema v1)
- **References:** E-005, FR-008
- **Effort:** M (3–5 days)
- **Owner:** Backend Engineer

**TCK-004: DNC List Manager Skeleton (Redis + PostgreSQL)**
- **Description:** API add_dnc, check_dnc; Redis cache (TTL 5 min)
- **References:** E-003, FR-006
- **Effort:** M (3–5 days)
- **Owner:** Backend Engineer

**TCK-005: CI/CD Pipeline (GitHub Actions / GitLab CI)**
- **Description:** Lint, test, build, Docker image push
- **References:** M0
- **Effort:** S (1–2 days)
- **Owner:** DevOps Lead

**TCK-006: Docker Compose Dev Environment**
- **Description:** PostgreSQL, Redis, all services locally runnable
- **References:** M0
- **Effort:** S (1–2 days)
- **Owner:** DevOps Lead

---

### Sprint 2 (M1: Telephony + STT/TTS + Orchestrator, Woche 3–4)

**TCK-007: Telephony Gateway (Twilio Integration)**
- **Description:** REST API dial, hangup, bridge; Twilio SDK
- **References:** E-002, FR-004
- **Effort:** M (3–5 days)
- **Owner:** Backend Engineer

**TCK-008: STT Service (Deepgram Integration)**
- **Description:** WebSocket streaming STT; latency tracking (P95/P99)
- **References:** E-001, NFR-001
- **Effort:** M (3–5 days)
- **Owner:** Backend Engineer

**TCK-009: TTS Service (ElevenLabs Integration)**
- **Description:** REST API synthesize; audio caching for common phrases
- **References:** E-001, ADR-003
- **Effort:** M (3–5 days)
- **Owner:** Backend Engineer

**TCK-010: Orchestrator Engine Skeleton (WebSocket + REST)**
- **Description:** WebSocket for audio stream, REST for initiate_call, emit_outcome
- **References:** E-001, FR-002
- **Effort:** L (5–8 days)
- **Owner:** Backend Engineer

**TCK-011: LLM Integration (OpenAI GPT-4 / Claude-3.5-Sonnet)**
- **Description:** REST API qualify_lead, detect_opt_out, propose_slots
- **References:** E-001, FR-005
- **Effort:** M (3–5 days)
- **Owner:** AI Engineer

**TCK-012: Basic Prometheus Metrics (STT, Orchestrator latency)**
- **Description:** Instrument STT latency, Orchestrator latency (P50/P95/P99)
- **References:** E-008, NFR-001, NFR-002
- **Effort:** S (1–2 days)
- **Owner:** DevOps Lead

---

### Sprint 3 (M2: Retry + Calendar ICS + Disclosure, Woche 5–6)

**TCK-013: Campaign Scheduler API (CSV Upload)**
- **Description:** POST /campaigns/{id}/leads/upload; validation, dedupe, DNC check
- **References:** E-006, FR-001
- **Effort:** M (3–5 days)
- **Owner:** Backend Engineer

**TCK-014: Retry Logic (Attempt 1→2: T+3–4h, Attempt 2→3: T+48h)**
- **Description:** Lead Queue Manager retry_policy; jitter ±15 min
- **References:** E-006, FR-002
- **Effort:** M (3–5 days)
- **Owner:** Backend Engineer

**TCK-015: Business-Hours Gate (08:00–18:00 Mon–Fri, Lead-lokal)**
- **Description:** Scheduler enforces 08:00–18:00; defer to next business day if outside
- **References:** E-006, CR-006
- **Effort:** S (1–2 days)
- **Owner:** Backend Engineer

**TCK-016: Feiertage DE Mapping (PLZ→Bundesland)**
- **Description:** Static holiday DB (2025–2026); PLZ→Bundesland lookup (e.g., 80xxx→Bayern)
- **References:** E-006, FR-003
- **Effort:** S (1–2 days)
- **Owner:** Backend Engineer

**TCK-017: Calendar ICS Delivery (E-Mail binnen 60s)**
- **Description:** Generate ICS file; send via SMTP; log T(IcsDelivered)
- **References:** E-004, FR-010
- **Effort:** M (3–5 days)
- **Owner:** Backend Engineer

**TCK-018: KI-Disclosure Enforcement (100% coverage)**
- **Description:** Orchestrator plays disclosure TTS at call start; log disclosureFlag=true
- **References:** E-001, FR-007, CR-003
- **Effort:** S (1–2 days)
- **Owner:** Backend Engineer

**TCK-019: Disclosure-Miss Alert (if >0.1%)**
- **Description:** Daily cron job; alert if `COUNT(disclosureFlag=false) / COUNT(CONNECTED) > 0.001`
- **References:** E-001, CR-003
- **Effort:** S (1–2 days)
- **Owner:** DevOps Lead

---

### Sprint 4 (M3: Booking ≥48h + Handover, Woche 7–8)

**TCK-020: Calendar OAuth2 (Google Calendar)**
- **Description:** OAuth2 flow; store access/refresh tokens (encrypted)
- **References:** E-004, FR-010
- **Effort:** M (3–5 days)
- **Owner:** Backend Engineer

**TCK-021: Calendar OAuth2 (Microsoft Outlook)**
- **Description:** OAuth2 flow; store access/refresh tokens (encrypted)
- **References:** E-004, FR-010
- **Effort:** M (3–5 days)
- **Owner:** Backend Engineer

**TCK-022: 48h Lead-Time Enforcement (≥98% compliance)**
- **Description:** Calendar API get_available_slots(min_lead_time=48h); filter slots <48h
- **References:** E-004, FR-009, CR-004
- **Effort:** S (1–2 days)
- **Owner:** Backend Engineer

**TCK-023: Exception Handling (<48h with override_flag + consent_documented)**
- **Description:** Allow <48h slots if override_flag=true AND consent_documented=true; track exception rate ≤2%
- **References:** E-004, CR-004
- **Effort:** S (1–2 days)
- **Owner:** Backend Engineer

**TCK-024: Event Creation (binnen 30s nach T(Booking))**
- **Description:** Call Google/Outlook API; log T(EventCreated); alert if >30s
- **References:** E-004, FR-010
- **Effort:** M (3–5 days)
- **Owner:** Backend Engineer

**TCK-025: Warm-Handover Flow (handoverStatus='HANDOVER_ACCEPTED')**
- **Description:** Trigger logic (Confidence <0.6 OR Lead-Wunsch); bridge calls; log handoverStatus
- **References:** E-009, FR-010, ADR-006
- **Effort:** L (5–8 days)
- **Owner:** Backend Engineer

**TCK-026: Dealer Availability Check**
- **Description:** Query dealer calendar is_available_now; bridge if available
- **References:** E-009, FR-010
- **Effort:** S (1–2 days)
- **Owner:** Backend Engineer

**TCK-027: Handover SLA Tracking (P90 ≤10 Min Business-Hours)**
- **Description:** Measure T(Handover-Request) → T(Human-Contact); alert if P90 >10 min
- **References:** E-009, NFR-004
- **Effort:** S (1–2 days)
- **Owner:** Backend Engineer

---

### Sprint 5 (M4: Observability/SLOs + Opt-Out + Cost, Woche 9–10)

**TCK-028: Prometheus + Grafana Dashboards (all NFRs)**
- **Description:** Dashboards for STT P95/P99, Orchestrator P50/P95/P99, Uptime, Opt-Out P95
- **References:** E-008, NFR-001, NFR-002, NFR-003, NFR-004
- **Effort:** M (3–5 days)
- **Owner:** DevOps Lead

**TCK-029: SLO Alerts (Alertmanager)**
- **Description:** Alerts for STT P95 >500ms, Orchestrator P95 >1.5s, Uptime <99.0%, Opt-Out P95 >5min
- **References:** E-008, NFR-001, NFR-002, NFR-003, NFR-004
- **Effort:** S (1–2 days)
- **Owner:** DevOps Lead

**TCK-030: Opt-Out Propagation (P95 <5 min)**
- **Description:** Redis cache invalidation; broadcast to Lead Queue Manager instances; measure latency
- **References:** E-003, NFR-004
- **Effort:** M (3–5 days)
- **Owner:** Backend Engineer

**TCK-031: Cost Tracking per Tenant (Dial + LLM + TTS + STT + Telephony)**
- **Description:** Instrument provider API calls; log costs per tenant; aggregate in DB
- **References:** E-010, ADR-009
- **Effort:** M (3–5 days)
- **Owner:** Backend Engineer

**TCK-032: Cost Dashboard (Guardrail 3: Cost-per-Meeting 50–70€)**
- **Description:** Grafana dashboard; alert if >80€ or +20% WoW
- **References:** E-010, ADR-009
- **Effort:** S (1–2 days)
- **Owner:** DevOps Lead

**TCK-033: Error Budget Tracking (99.0% SLO)**
- **Description:** Calculate error budget (100.8 min/week); alert if >50% consumed in <3 days
- **References:** E-008, NFR-003
- **Effort:** S (1–2 days)
- **Owner:** DevOps Lead

---

### Sprint 6 (M5: Hardening + Load 2k Leads/Day, Woche 11–12)

**TCK-034: Multi-Provider Failover (Twilio + Vonage)**
- **Description:** Circuit breaker (3 failures → switch); health probes (30s interval)
- **References:** E-002, ADR-001
- **Effort:** M (3–5 days)
- **Owner:** Backend Engineer

**TCK-035: Load Testing (2k Leads/Day/Tenant)**
- **Description:** k6 / Locust scripts; measure throughput, latency, error rate
- **References:** NFR-007
- **Effort:** M (3–5 days)
- **Owner:** QA Engineer

**TCK-036: Horizontal Scaling (Orchestrator, Lead Queue Manager)**
- **Description:** Kubernetes HPA; scale based on CPU/memory/queue depth
- **References:** M5
- **Effort:** S (1–2 days)
- **Owner:** DevOps Lead

**TCK-037: DPA-Gate Enforcement (Onboarding Flow)**
- **Description:** Block API calls if dpa_signed=false; DocuSign integration
- **References:** E-007, NFR-010
- **Effort:** M (3–5 days)
- **Owner:** Backend Engineer

**TCK-038: GDPR APIs (Art. 15/17/21)**
- **Description:** GET /gdpr/export, POST /gdpr/delete; test right to access, erasure, object
- **References:** E-007, CR-005
- **Effort:** M (3–5 days)
- **Owner:** Backend Engineer

---

### Sprint 7 (M6: Scale 10k Leads/Day + Go-Live, Woche 13–14)

**TCK-039: Load Testing (10k Leads/Day/Tenant)**
- **Description:** k6 / Locust scripts; scale test; measure P50/P95/P99 latency
- **References:** NFR-007 @M6 target
- **Effort:** M (3–5 days)
- **Owner:** QA Engineer

**TCK-040: Security Audit (Penetration Test, GDPR Compliance Review)**
- **Description:** External auditor; remediate critical findings; GDPR compliance report
- **References:** E-007, M6
- **Effort:** L (5–8 days, includes ext. auditor)
- **Owner:** Security Lead

---

## 5. Risks & Mitigations

| Risk | Impact | Probability | Mitigation | Owner | Trigger |
|------|--------|-------------|------------|-------|---------|
| **Provider-Ausfall (Telephony)** führt zu 0% Uptime | High | Medium | Multi-Provider Failover (Twilio + Vonage); Circuit Breaker; Health Probes (30s) | DevOps Lead | 3 consecutive failures |
| **LLM-Turn-Explosion** (>5 Turns/Gespräch) → Cost-per-Meeting >80€ | Medium | High | Prompt optimization; Turn-Reduktion; Alert if avg. turns >5; Guardrail 3 alert | AI Engineer | Cost >80€ WoW |
| **Lead-Datenqualität** (<90% valid) → hohe Invalid-Number-Rate | Medium | Medium | HLR/Carrier Lookup (Twilio Lookup API); Pre-validation; Alert if invalid rate >10% | Backend Engineer | Invalid rate >10% daily |
| **Feiertags-Mapping-Fehler** (PLZ→Bundesland) → Calls an Feiertagen | Low | Medium | Static holiday DB (DE 2025–2026); Manual spot-check; Daily audit query | Backend Engineer | Audit finds violations |
| **STT-Latenz-Degradation** (P95 >500ms) → NFR-001 breach | High | Medium | Multi-Provider STT Routing (Deepgram + Google); Auto-failover if P95 >500ms for >5 min | DevOps Lead | P95 >500ms for 5 min |
| **Orchestrator-Latenz-Spike** (P95 >1.5s) → NFR-002 breach | High | Medium | LLM streaming; Caching; Auto-scale Orchestrator pods; Alert if P95 >1.5s | DevOps Lead | P95 >1.5s for 5 min |
| **Calendar-API-Down** (Google/Outlook) → Booking failures | Medium | Low | Fallback: ICS per E-Mail (no API sync); Alert if API down >5 min; outcome='CONNECTED_QUALIFIED_CALLBACK' | Backend Engineer | API down >5 min |
| **DPA-Verzögerung** (Tenant-Legal-Review >5 Tage) → Go-Live-Verzug | Medium | High | DPA-Template vorvalidiert; DocuSign auto-reminder; Eskalation bei Verzögerung >5d | Legal/PM | Delay >5 days |
| **Cross-Tenant-Datenleak** (RLS-Bug) → Compliance-Breach | Critical | Low | RLS (Row-Level Security) enforced; Penetration test; Bug-Bounty-Programm | Security Lead | Penetration test finding |
| **Opt-Out-Fehlgriffe >0.5%** → CR-002 breach → Kampagnen-Stopp | High | Low | DNC-Check 100% coverage; Pre-call check; Daily audit; Alert if >0.5% | Backend Engineer | Opt-Out-Fehlgriffe >0.5% daily |

---

## 6. Dependencies & ADR Gates

### ADR-006: Handover als Flag (kein neues Outcome)
**Status:** PROPOSED (pending approval)
**Blocking:** M3 (Warm-Handover Flow)
**Gate Type:** Soft Gate (can proceed with flag approach, pending formal approval)
**Decision Required:** Confirm handoverStatus flag approach (no new outcome token `CONNECTED_QUALIFIED_HANDOVER`)
**Owner:** Product/Arch
**Target Resolution:** Before M3 (Woche 7)

### ADR-009: Cost Model & Provider Hedging
**Status:** PROPOSED (pending approval)
**Blocking:** M4 (Cost Controls)
**Gate Type:** Soft Gate (can proceed with Appendix B cost model, pending formal approval)
**Decision Required:** Confirm Cost Model assumptions (€0.60–€0.75/call) and multi-provider hedging strategy
**Owner:** Finance/Arch
**Target Resolution:** Before M4 (Woche 9)

### External Dependencies
- **Twilio/Vonage Contracts:** Must be signed before M1 (Woche 3)
- **Deepgram/ElevenLabs/OpenAI API Keys:** Must be provisioned before M1 (Woche 3)
- **Google/Microsoft OAuth2 Apps:** Must be created before M3 (Woche 7)
- **Security Audit Vendor:** Must be selected before M6 (Woche 13)

---

## 7. Rollout & Feature Flags

### Feature Flags (LaunchDarkly / Unleash)

| Flag | Default | M0 | M1 | M2 | M3 | M4 | M5 | M6 | Description |
|------|---------|----|----|----|----|----|----|----|-|
| `multi_provider` | false | false | false | false | false | false | **true** | true | Enables Multi-Provider Routing (Twilio + Vonage) |
| `retry_attempt_3_enabled` | true | true | true | true | true | true | true | true | Enables 3rd retry attempt (Post-MVP: konfigurierbar per Tenant) |
| `calendar_csv_fallback` | true | true | true | **false** | false | false | false | false | Allows CSV fallback for Calendar slots (degrades KPI-Messbarkeit) |
| `handover_enabled` | false | false | false | false | **true** | true | true | true | Enables Warm-Handover flow (§2.3 Tech Spec) |
| `stt_multi_provider` | false | false | false | false | false | **true** | true | true | Enables Multi-Provider STT Routing (Deepgram + Google) |
| `cost_tracking_enabled` | false | false | false | false | **true** | true | true | true | Enables cost tracking per tenant (Dial + LLM + TTS + STT) |

**Rollout Strategy:**
- **M0–M2:** Feature development (flags off except defaults)
- **M3:** Enable calendar_csv_fallback=false (API-only), handover_enabled=true
- **M4:** Enable cost_tracking_enabled=true, stt_multi_provider=true
- **M5:** Enable multi_provider=true
- **M6:** All flags stable; Go-Live ready

---

## 8. Acceptance Gates (Go/No-Go)

**Measurable Gates from PRD/Tech Spec (must be met before Go-Live):**

### Functional Gates
- [ ] **FR-001:** CSV upload success rate ≥90% (valid leads / uploaded rows)
- [ ] **FR-002:** Max 3 attempts enforced (100% compliance)
- [ ] **FR-003:** Business-Hours compliance: `COUNT(Calls outside 08:00–18:00 Mon–Fri) = 0`
- [ ] **FR-005:** Script adherence ≥95% (Prio 1–3 pain points)
- [ ] **FR-006:** DNC check coverage: `COUNT(dncCheckTs IS NOT NULL) / COUNT(Dial Attempts) = 100%`
- [ ] **FR-007:** KI-Disclosure: `COUNT(disclosureFlag=true) / COUNT(CONNECTED) = 100%`
- [ ] **FR-009:** 48h Lead-Time compliance: `COUNT(Appointments ≥48h WHERE overrideFlag=false) / COUNT(Appointments) ≥ 98%`
- [ ] **FR-010:** Kalender-Buchungserfolg: `COUNT(T(EventCreated) IS NOT NULL) / COUNT(CONNECTED_QUALIFIED_BOOKED) ≥ 95%`
- [ ] **FR-011:** Kalender-Annahme: `COUNT(T(EventAccepted) IS NOT NULL binnen 24h) / COUNT(T(EventCreated)) ≥ 85%`

### Non-Functional Gates
- [ ] **NFR-001:** STT latency P95 <500ms, P99 <700ms (measured over 1000 calls)
- [ ] **NFR-002:** Orchestrator latency P50 <1s, P95 <1.5s, P99 <2.5s (measured over 1000 calls)
- [ ] **NFR-003:** Uptime SLO ≥99.0% rolling 7-day (projected monthly SLA ≥99.5%)
- [ ] **NFR-004:** Opt-Out propagation P95 <5 min (measured over 100 opt-outs)
- [ ] **NFR-005:** PII encryption at rest (AES-256) and in transit (TLS 1.3) verified (audit)
- [ ] **NFR-006:** Audit trail retention 13 months (cron job automated)
- [ ] **NFR-007:** Throughput ≥10k Leads/Day/Tenant (load test passed)

### Compliance Gates
- [ ] **CR-001:** Germany-only operation verified (no calls outside DE)
- [ ] **CR-002:** Opt-Out-Fehlgriffe ≤0.5% (measured over 1000 calls)
- [ ] **CR-003:** KI-Disclosure 100% (Disclosure-Miss ≤0.1%)
- [ ] **CR-004:** 48h Lead-Time compliance ≥98%, Exception rate ≤2%
- [ ] **CR-005:** GDPR APIs tested (Art. 15/17/21)
- [ ] **CR-006:** Business-Hours compliance 100% (08:00–18:00 Mon–Fri)

### Security Gates
- [ ] **NFR-008:** Multi-Tenant isolation verified (penetration test 0 critical findings)
- [ ] **NFR-009:** Encryption audit passed (AES-256, TLS 1.3)
- [ ] **NFR-010:** DPA-Gate: `COUNT(Tenants with signed DPA) / COUNT(Active Tenants) = 100%`
- [ ] **NFR-011:** Event-Vollständigkeit: `COUNT(Events logged) / COUNT(Events expected) = 100%`

### Guardrails (KPIs)
- [ ] **Guardrail 1:** 48h-Kontaktquote 35–50% (measured over 1000 leads)
- [ ] **Guardrail 2:** No-Show-Rate <15% (measured over 100 meetings)
- [ ] **Guardrail 3:** Cost-per-Meeting 50–70€ (measured over 100 meetings)
- [ ] **Guardrail 4:** Opt-Out-Fehlgriffe ≤0.5% (measured over 1000 calls)

### ADR Gates
- [ ] **ADR-006:** Handover als Flag approved (no new outcome token)
- [ ] **ADR-009:** Cost Model approved (Appendix B assumptions validated)

### External Gates
- [ ] **Security Audit:** Penetration test completed (0 critical findings)
- [ ] **GDPR Compliance Review:** External auditor report (approved)
- [ ] **DPA-Template:** Legal review completed (approved)

---

**END OF IMPLEMENTATION PLAN (DRAFT v0.1)**
