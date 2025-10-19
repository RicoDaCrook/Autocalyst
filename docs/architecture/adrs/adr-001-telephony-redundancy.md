---
adr_id: adr-001
title: "Multi-Provider Telephony Redundancy"
status: PROPOSED
date: 2025-10-18
deciders: [Architect, DevOps]
phase: M3
tickets: [TCK-020]
---

# ADR-001: Multi-Provider Telephony Redundancy

## Context

Autocalyst's M3 Telephony Pipeline (Epic-03) benötigt hochverfügbare SIP-Connectivity für Outbound-Calls. Ein Single-Provider-Setup (nur Twilio) birgt Risiken:
- **Vendor Lock-In:** Keine Ausweichmöglichkeit bei Twilio-Downtime oder Rate-Limits.
- **Geographische Beschränkungen:** Twilio hat in manchen Regionen (DACH) höhere Latenz als lokale Carrier.
- **Cost Optimization:** Bulk-Routing zu günstigerem Secondary-Provider für Standard-Calls.

**Anforderungen aus Epic-03:**
- NFR-002: Call Setup Latency P95 <1.5s (E2E).
- NFR-003: Failover bei Provider-Down <10s.
- Ziel: Uptime ≥99.5% (composite SLA aus Multi-Provider).

**Kontext:** M3 plant 1000–5000 Calls/Tag; bei Single-Provider-Fail würde Geschäft komplett stoppen.

## Decision

**Wir implementieren Multi-Provider Telephony mit Primary/Secondary Failover:**

1. **Primary Provider: Twilio**
   - Globale Präsenz, stabile WebRTC/SIP-APIs, 99.95% SLA.
   - Nutzen Twilio Elastic SIP Trunking für Outbound-Calls.
   - Webhook-basierte Call-Status-Callbacks (Normalized States).

2. **Secondary Provider: Vonage (ehem. Nexmo)**
   - DACH-fokussierte Nummernpools, oft günstigere Rates.
   - Backup bei Twilio-Downtime (Health-Check alle 30s).
   - Gleiche Callback-Normalisierung wie Twilio (Adapter-Pattern).

3. **Routing-Logik (Orchestrator → Telephony Gateway):**
   - Default: Twilio für alle Calls.
   - Health-Check: `GET /health` an Twilio (Timeout 2s); bei 2 Fails → Vonage.
   - Manual Override: Tenant-Config `preferred_provider: vonage` (Cost-Optimization).
   - Fallback Chain: `Twilio → Vonage → Fail (DNC_BLOCKED ähnlich behandeln)`.

4. **Normalized Call States:**
   - Beide Provider liefern unterschiedliche Webhooks (Twilio: `initiated/ringing/answered`, Vonage: `started/answered`).
   - Telephony Gateway normalisiert zu: `INITIATED → RINGING → CONNECTED → COMPLETED`.
   - Event Store sieht einheitliche `T(CallStart)`, `T(FirstConnected)`, unabhängig vom Provider.

5. **Failover SLO:**
   - Health-Check alle 30s; bei Fail → Switch in <10s (NFR-003).
   - Prometheus Metric: `telephony_provider_failover_total{from, to}`.
   - PagerDuty Alert bei >5 Failovers/Stunde.

## Consequences

### Positive

- **Erhöhte Uptime:** Composite SLA ~99.95% (Twilio) + 99.9% (Vonage) → effektiv >99.98% (bei unabhängigen Ausfällen).
- **Kostenoptimierung:** Bulk-Calls zu Vonage routbar (z.B. 20% günstiger für DACH).
- **Geografische Flexibilität:** DACH-Calls via Vonage → niedrigere Latenz (oft <200ms vs. Twilio US-Routing).
- **Vendor Independence:** Kein Lock-In; einfacher Provider-Wechsel durch Adapter-Pattern.

### Negative

- **Komplexität:** Zwei Provider → doppelte Webhook-Logik, doppelte Credentials, doppelte Testing-Suites.
- **Kosten (Dev):** Initial +2 Wochen Implementierung (Adapter + Health-Check + Tests).
- **Operational Overhead:** Zwei SLAs zu monitoren, zwei Support-Kanäle.
- **Eventual Consistency:** Health-Check 30s Interval → bis zu 30s Latenz bei Erkennung von Provider-Down (Trade-off zu konstanter Health-Check-Load).

## Alternatives Considered

**Alternative A: Single-Provider (nur Twilio)**
- ✅ Einfacher, weniger Code.
- ❌ Single Point of Failure; keine Cost-Optimization; Vendor Lock-In.
- **Rejected:** Risiko zu hoch für Production-System mit Business-Impact.

**Alternative B: Load Balancer + Drei Provider (Twilio, Vonage, Plivo)**
- ✅ Noch höhere Uptime (99.99%+).
- ❌ Overhead: 3× Credentials, 3× Testing, 3× Billing-Integration.
- **Rejected:** Overkill für M3; Post-M3 Skalierung möglich.

**Alternative C: Self-Hosted Asterisk/FreeSWITCH mit SIP-Trunks**
- ✅ Volle Kontrolle, langfristig günstiger.
- ❌ Hoher Ops-Aufwand (VoIP-Expertise, Carrier-Verträge, DDOS-Schutz).
- **Rejected:** M3 Fokus auf Time-to-Market; Self-Hosted Post-M3.

## Open Questions

1. **Vonage Rate-Limits:** Wie viele concurrent Calls unterstützt Vonage Trial/Starter-Plan? → Klären vor M3 Launch.
2. **Webhook Retry:** Bei Failover mid-call: Wie garantieren wir, dass Callbacks nicht verloren gehen? → Idempotent Event Store Writes mit `call_id` Dedup.
3. **Cost Monitoring:** Separate Prometheus Dashboards für Twilio vs. Vonage Spend? → Ja, Metric `telephony_cost_usd_total{provider}`.

## Related Components

- **component-telephony-gateway** (Primary implementer: Adapter für Twilio/Vonage, Health-Check, Routing-Logic).
- **component-orchestrator** (Consumer: Ruft `dial()` ohne Provider-Awareness).
- **Event Store** (Normalized Events: `T(CallStart)`, `T(FirstConnected)` unabhängig vom Provider).
