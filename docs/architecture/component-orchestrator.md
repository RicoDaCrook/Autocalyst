---
component_id: component-orchestrator
title: "Architecture Component: Orchestrator Engine"
phase: M3
tickets: [TCK-020, TCK-021, TCK-022]
status: DRAFT
dependencies: [component-telephony-gateway, component-stt-tts, component-calendar-integration]
related_adrs: [adr-004, adr-006]
---

# Component: Orchestrator Engine

## 1. Responsibility
Steuert die komplette Echtzeit-Call-Logik als zustandsbasierte Engine: verbindet Telephony-Gateway, STT/TTS und LLM, erzwingt Compliance (DNC vor Dial, KI-Disclosure vor Dialog), verwaltet Gesprächsphasen und emittiert normalisierte Events in den Event Store. Persistiert flüchtigen Gesprächskontext in Redis (TTL ≥ 1h).

## 2. State Machine & Phases
Phasen: `INIT → DISCLOSURE → QUALIFICATION → CONFIRMATION → (BOOKING|HANDOVER) → WRAPUP`
- **INIT**: Lead laden, DNC prüfen, Dial an Gateway auslösen.
- **DISCLOSURE**: Disclosure abspielen; `disclosureFlag=true` setzen (TCK-018).
- **QUALIFICATION**: STT↔LLM↔TTS Schleife (Einwände, RAG-Zitate).
- **CONFIRMATION**: Zusammenfassen, nächste Schritte.
- **BOOKING**: Slot-Flow (≥48h Guardrail; Epic-04 Hook).
- **HANDOVER**: Warm Handover an Human (Flag-basiert, ADR-006).
- **WRAPUP**: Outcome bestimmen, Metriken & Events schreiben.

Transitions (Beispiele):
- CONNECTED ⇒ DISCLOSURE (immer).
- DISCLOSURE ⇒ QUALIFICATION (nur wenn Flag gesetzt).
- QUALIFICATION ⇒ BOOKING | HANDOVER | WRAPUP (policy-/intent-basiert).
- Fehler ⇒ WRAPUP mit Disposition (`FAILED`, `NO_ANSWER`, `BUSY`, …).

## 3. Contracts (Service-intern)

**3.1 REST API**
- `POST /api/v1/calls/start`
  Req: `{ "tenant_id","lead_id","campaign_id","phone_number" }` → Dial triggern
  Rsp: `{ "call_id","status":"INITIATED" }`
- `POST /api/v1/calls/{call_id}/append-transcript`
  Req: `{ "role":"user|assistant","text","ts" }` → Kontext anreichern
  Rsp: `{ "status":"appended" }`
- `POST /api/v1/calls/{call_id}/disclosure`  (TCK-018)
  Marks disclosure given; wechselt Phase zu `QUALIFICATION`.
  Rsp: `{ "status":"disclosure_given","disclosure_given_ts" }`
- `POST /api/v1/calls/{call_id}/booking`
  Req: `{ "appointment_slot": "ISO8601" }` (≥48h Compliance-Hook)
  Rsp: `{ "status":"booking_created","appointment_id","appointment_slot" }`
- `POST /api/v1/calls/{call_id}/handover`
  Req: `{ "dealer_id","context_summary" }`
  Rsp: `{ "status":"handover_requested","handover_id" }`
- `POST /api/v1/calls/{call_id}/complete`
  Req: `{ "outcome","duration_sec","summary" }`
  Rsp: `{ "status":"completed" }`

**3.2 Integrationen**
- **Telephony-Gateway** (HTTP): `dial()`, `hangup()`, Status-Callbacks → Normalized Call States.
- **STT** (WS): `STT_INTERIM/FINAL` Frames.
- **TTS** (HTTP): `synthesize()` → Audio-URL/Stream.
- **Event Store** (HTTP): `emit(event)`; u.a. `CALL_STARTED`, `CALL_CONNECTED`, `DISCLOSURE_GIVEN`, `CALL_OUTCOME`.

**3.3 Datenhaltung**
- Redis Key: `call:{call_id}` → `{ phase, transcript[], disclosure_given, timers… }` (TTL 3600s).

## 4. Sequence (High-Level Happy Path)
1. `POST /calls/start` → Orchestrator validiert Lead & DNC → `dial()` am Telephony-Gateway.
2. Gateway Callback `CONNECTED` → Orchestrator setzt `T(FirstConnected)` und Phase `DISCLOSURE`.
3. Orchestrator triggert TTS Disclosure; `POST /calls/{id}/disclosure` setzt Flag, Phase `QUALIFICATION`.
4. Duplex-Loop: STT Interims/Final → LLM Antwort → TTS Audio an Gateway.
5. Bei Terminabsicht: `POST /calls/{id}/booking` (≥48h-Rule Hook) → Event `BOOKING_CREATED`.
6. Alternativ Warm Handover: `POST /calls/{id}/handover` → Event `HANDOVER_REQUESTED`.
7. Abschluss: `POST /calls/{id}/complete` → Event `CALL_OUTCOME` mit Disposition & Metriken; Kontext in Redis bleibt bis TTL.
