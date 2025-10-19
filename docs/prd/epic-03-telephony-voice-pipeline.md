---
epic_id: epic-03-telephony-voice-pipeline
title: "M3 Epic: Telephony & Voice Pipeline (Twilio/Deepgram Integration)"
tickets: [TCK-020, TCK-021, TCK-022]
phase: M3
priority: P0
dependencies: [epic-01-lead-ingestion, epic-02-retry-scheduling]
status: DRAFT
owner: dev-team
components: [component-telephony-gateway, component-stt-tts, component-orchestrator]
adrs: [adr-001, adr-002, adr-003, adr-004]
---

# Epic 03: Telephony & Voice Pipeline (Twilio/Deepgram)

## 1. Scope
Integration eines Telephony-Gateways (Twilio, MVP), Echtzeit-STT (Deepgram), TTS (ElevenLabs oder Google TTS) und Orchestrator-Steuerung für KI-Telefonate. Fokus: verlässliches Wählen, Disclosure, bidirektionales Audio-Streaming, LLM-Antwortlogik, Outcomes & Events.

**In-Scope**
- Outbound-Dial (DE-Rufnummern), Hangup, Status-Callbacks
- STT Streaming (WS) inkl. Zwischenhypothesen + Final
- TTS Streaming/Chunked Playback, Phrase-Caching für Standardtexte (Intro/Disclosure)
- KI-Disclosure 100% (CR-003), DNC-Check vor JEDEM Call
- Outcome-Events laut *event-schema-v1.md*

**Out-of-Scope (M3)**
- Multi-Provider-Failover (Vonage) → ADR-001, Post-M3
- Agent-Handover-Flows (vollständig) → Epic-06
- Vollständige Kalender-Buchung → Epic-04 (nur Hook vorbereiten)

## 2. User Stories
- **US-003** Als Angerufener möchte ich zu Beginn informiert werden, dass eine KI spricht, damit ich transparent entscheiden kann (CR-003).
- **US-004** Als System möchte ich Einwände erkennen und faktenbasiert mit Zitaten aus der Wissensbasis antworten (RAG).

## 3. Functional Requirements (FR)
- **FR-006 — DNC vor Call:** Vor JEDEM Dial `is_opted_out(phone_number)` prüfen. Bei Opt-Out → kein Dial, Event `DNC_BLOCKED`.
- **FR-007 — KI-Disclosure:** Vor inhaltlichen Dialogen Disclosure-Ansage abspielen; Flag `disclosureFlag=true` im ersten CONNECTED-Event setzen.
- **FR-008 — RAG-Antworten:** LLM muss Quellen zitieren; Antworten mit Kurz-Belegen liefern (max. 2).
- **FR-009 — Audio-Pipeline:** Full-Duplex: Mic→STT→LLM→TTS→AudioOut; LLM-Streaming (frühe Token priorisieren).
- **FR-010 — Outcomes:** Mindestens `CONNECTED_QUALIFIED_BOOKED | CONNECTED_QUALIFIED_CALLBACK | CONNECTED_DISQUALIFIED | NO_ANSWER | BUSY | VOICEMAIL`.
- **FR-011 — Errors/Retry:** Netzwerkfehler ≤3 automatische Wiederverbindungsversuche (Backoff 250/500/1000 ms), dann sauberer Abbruch + Event.

## 4. Non-Functional Requirements (NFR)
- **NFR-001 (STT):** P95 < 500 ms End-to-End (Audio-Ingress → Final Hypothesis).
- **NFR-002 (Orchestrator):** P50 < 1.0 s, P95 < 1.5 s (STT-Final → TTS-Start).
- **NFR-003 (Uptime):** 99.5 % monatlich (MVP ohne aktives Failover, Monitoring Pflicht).
- **NFR-004 (Privacy/GDPR):** Audio nur temporär für STT/TTS; PII minimieren; Opt-Out jederzeit.

## 5. Compliance Requirements (CR)
- **CR-003 — AI Disclosure 100 %:** Bei allen CONNECTED-Calls `disclosureFlag=true`. Audit alarmiert bei ≥0.1 % Misses.
- **CR-006 — Business-Hours:** Calls nur Mo–Fr 08:00–18:00 (Durchsetzung im Scheduler, hier respektieren).

## 6. Schnittstellen (Contracts)
**Input an Orchestrator**
```json
{
  "lead_id": "uuid",
  "tenant_id": "uuid",
  "campaign_id": "uuid",
  "phone_number": "E.164",
  "attempt": 1
}
```

**Output (Outcome-Event)**
```json
{
  "event_id": "uuid",
  "timestamp": "ISO8601",
  "lead_id": "uuid",
  "outcome": "CONNECTED_QUALIFIED_BOOKED",
  "disclosureFlag": true,
  "T(CallStart)": "ISO8601",
  "T(FirstConnected)": "ISO8601",
  "call_duration_sec": 180,
  "transcript_summary": "string"
}
```

## 7. Event Schema Fields (Mapping zu event-schema-v1.md)
- `outcome` — ENUM (siehe FR-010)
- `disclosureFlag` — boolean (CR-003)
- `T(CallStart)`, `T(FirstConnected)` — ISO8601
- `call_duration_sec` — int
- `transcript_summary` — string (optional, max. 500 Zeichen)

## 8. Acceptance Criteria (Gherkin)

### AC-03-1: DNC-Check blockiert Opt-Out-Leads
```gherkin
Given Lead "L001" mit phone_number "+49301234567" ist auf DNC-Liste
When Orchestrator startet Call für "L001"
Then wird kein Dial durchgeführt
And Event `outcome=DNC_BLOCKED` wird emittiert
And Lead-Status = "DNC"
```

### AC-03-2: KI-Disclosure bei CONNECTED
```gherkin
Given Lead "L002" wird angerufen
When Call wird beantwortet (T(FirstConnected) gesetzt)
Then spielt TTS Disclosure-Text: "Dies ist ein automatisierter Anruf von Autocalyst..."
And Event mit `disclosureFlag=true` wird geloggt
And Disclosure-Flag-Coverage = 100%
```

### AC-03-3: STT-Latenz P95 <500ms
```gherkin
Given 100 CONNECTED-Calls laufen
When STT verarbeitet Audio-Chunks
Then P95(Audio-Ingress → Final Hypothesis) < 500 ms
And P99 < 700 ms
```

### AC-03-4: Orchestrator-Latenz P95 <1.5s
```gherkin
Given CONNECTED-Call läuft
When STT liefert Final Hypothesis
Then P50(STT-Final → TTS-Start) < 1.0 s
And P95 < 1.5 s
And P99 < 2.5 s
```

### AC-03-5: Outcome-Events korrekt emittiert
```gherkin
Given Lead "L003" wird qualifiziert und Termin gebucht
When Call endet
Then Event `outcome=CONNECTED_QUALIFIED_BOOKED` wird emittiert
And Event enthält `T(CallStart)`, `T(FirstConnected)`, `call_duration_sec`
```

## 9. Dependencies
- **epic-01-lead-ingestion:** Lead-Queue muss existieren (Leads verfügbar)
- **epic-02-retry-scheduling:** Retry-Logik für Failover-Tests (NO_ANSWER → Retry)
- **event-schema-v1.md:** Outcome-Tokens, Event-Felder

## 10. Risks & Mitigations

| Risk | Probability | Impact | Mitigation |
|------|------------|--------|------------|
| Twilio-Ausfall → 0% Calls | Medium | High | **Post-M3:** ADR-001 (Vonage Failover); **M3:** Monitoring + Manual-Failover-Plan |
| STT-Latenz >500ms P95 | Medium | Medium | Provider-Benchmark (Deepgram vs. AssemblyAI); EU-Deployment (Frankfurt) |
| LLM-Rate-Limits → Call-Abbruch | Medium | High | Multi-Provider-Hedging (GPT-4 + Claude-3.5); Request-Batching + Exponential-Backoff |
| Disclosure-Miss (CR-003-Verletzung) | Low | Critical | Unit-Tests (Disclosure-Flag in 100% Mocks); Daily-Audit (Alarm bei ≥0.1% Miss) |
| Audio-Pipeline-Bugs (Echo, Latenz) | Medium | Medium | E2E-Tests mit echten Calls (Testleads); Twilio-Echo-Cancellation aktivieren |

## 11. Related ADRs
- **adr-001-telephony-redundancy.md:** Multi-Provider-Strategie (Twilio + Vonage, Post-M3)
- **adr-002-stt-routing.md:** Deepgram Primary, Google STT Fallback
- **adr-003-tts-caching.md:** Phrase-Caching für Disclosure/Intro (Latenz-Reduktion)
- **adr-004-llm-prompt-engineering.md:** Prompt-Only (kein Fine-Tuning im MVP)

## 12. Related Architecture Components
- **component-orchestrator.md:** Call-State-Machine, LLM-Integration
- **component-telephony-gateway.md:** Twilio SIP-Trunk, Dial/Hangup
- **component-stt-tts.md:** Deepgram STT, ElevenLabs/Google TTS
- **compliance-policies.md:** DNC-Check-Mechanismus, Disclosure-Enforcement

## 13. Test Plan

### 13.1 Unit Tests
- **Orchestrator:**
  - `test_dnc_check_blocks_opted_out_lead()` → Kein Dial bei DNC
  - `test_disclosure_flag_set_on_connected()` → `disclosureFlag=true` bei CONNECTED
  - `test_outcome_event_emitted()` → Alle Outcomes korrekt emittiert
- **STT Service:**
  - `test_stt_streaming_latency()` → Mock Audio → P95 <500ms
- **TTS Service:**
  - `test_phrase_caching_hit()` → Disclosure aus Cache → Latenz <100ms

### 13.2 Integration Tests
- **Telephony + Orchestrator:**
  - `test_outbound_dial_connected()` → Twilio Dial → Call answered → Event `CALL_CONNECTED`
  - `test_outbound_dial_no_answer()` → Twilio Dial → No answer (30s timeout) → Event `NO_ANSWER`
  - `test_disclosure_played_on_connect()` → TTS Disclosure → Audio-Stream → Event `disclosureFlag=true`
- **STT/TTS + LLM:**
  - `test_conversation_flow_qualification()` → STT → LLM → TTS → Outcome `CONNECTED_QUALIFIED_BOOKED`
  - `test_rag_citation_in_response()` → LLM-Antwort enthält Quelle (max. 2 Belege)

### 13.3 E2E Tests
- **Real Call (Sandbox):**
  - 10 Testleads → Twilio Sandbox-Rufnummern
  - Erwartung:
    - ✅ 10/10 Disclosure-Flag gesetzt
    - ✅ P95 STT-Latenz <500ms
    - ✅ P95 Orchestrator-Latenz <1.5s
    - ✅ Alle Outcomes korrekt (CONNECTED/NO_ANSWER/VOICEMAIL)
- **Compliance-Audit:**
  - SQL-Query: `SELECT COUNT(*) FROM events WHERE outcome LIKE 'CONNECTED_%' AND disclosureFlag != true` → **MUSS 0 sein**

### 13.4 Performance Tests
- **Load Test:**
  - 100 parallele Calls → Orchestrator-Throughput messen
  - Ziel: ≥10 Calls/Sekunde (MVP)
- **Latenz-Tracking:**
  - Prometheus-Metriken: `stt_latency_p95`, `orchestrator_latency_p95`
  - Grafana-Dashboard: Echtzeit-Alerts bei P95 >500ms (STT) oder >1.5s (Orchestrator)

---

**Status:** DRAFT (bereit für SM → Story-Breakdown)
**Owner:** dev-team
**Review:** Architect + QA (Risk-Assessment *risk, Test-Design *design)
