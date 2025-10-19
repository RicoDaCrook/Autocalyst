---
component_id: component-telephony-gateway
title: "Architecture Component: Telephony Gateway"
phase: M3
tickets: [TCK-020]
status: DRAFT
dependencies: []
related_adrs: [adr-001]
---

# Component: Telephony Gateway (Twilio MVP)

## 1. Responsibility
Stellt eine einheitliche Telephony-Schnittstelle bereit (Outbound Dial, Hangup, Status-Callbacks, Audio-In/Out Hooks), kapselt Provider-Details (Twilio primär), setzt Compliance-Guards (DNC respektieren, Disclosure-Flow triggern) und liefert normalisierte Call-Events an den Orchestrator/Event-Store.

## 2. Providers & Mode
- **Primary:** Twilio (M3 MVP)
- **Fallback:** Vonage (Post-M3, siehe ADR-001)
- **Mode:** Outbound only (Inbound nur spätere Phase)

## 3. Contracts (Service-intern)

**3.1 REST API (Gateway)**
- `POST /api/v1/telephony/dial`
  Req: `{ "tenant_id":"uuid","call_id":"uuid","phone_number":"+49...","from_number":"+49...","record":false }`
  Rsp: `{ "provider":"twilio","provider_call_id":"string","status":"INITIATED","ts":"ISO8601" }`
- `POST /api/v1/telephony/hangup`
  Req: `{ "call_id":"uuid","reason":"NORMAL_CLEARING|COMPLIANCE|ERROR" }`
  Rsp: `{ "status":"HANGUP_REQUESTED","ts":"ISO8601" }`
- `POST /callbacks/twilio/status` (Webhook)
  Req: Twilio form payload (CallSid, CallStatus, From, To, Timestamp, Signature …)
  Rsp: `200 OK`
- `POST /callbacks/twilio/media` (optional, später für Media Streams / WebSocket Bridge)

**3.2 Events → Orchestrator/Event-Store**
Normalisierte Zustände:
`INITIATED | RINGING | CONNECTED | COMPLETED | BUSY | NO_ANSWER | FAILED | CANCELED`

Mapping (Twilio → Normalized):
- `queued|ringing` → `RINGING`
- `in-progress|answered` → `CONNECTED`
- `completed` → `COMPLETED`
- `busy` → `BUSY`
- `no-answer` → `NO_ANSWER`
- `failed|canceled` → `FAILED|CANCELED`

## 4. Sequence (Outbound Happy Path)
1. Orchestrator → Gateway: `dial()`
2. Gateway → Twilio: create call
3. Twilio → Gateway (status cb): `ringing` → emit `RINGING`
4. Twilio → Gateway (status cb): `answered` → emit `CONNECTED`
5. Orchestrator triggert Disclosure (TTS) und Konversation
6. Call Ende → Twilio `completed` → Gateway emit `COMPLETED` (+disposition)
