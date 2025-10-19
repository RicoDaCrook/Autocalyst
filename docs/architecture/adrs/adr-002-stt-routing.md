---
adr_id: adr-002
title: "Multi-Provider STT Routing"
status: PROPOSED
date: 2025-10-18
deciders: [Architect, DevOps]
phase: M3
tickets: [TCK-021]
---

# ADR-002: Multi-Provider STT Routing

## Context

Autocalyst's M3 Voice Pipeline (Epic-03) benötigt Echtzeit-Transkription (STT) für Duplex-Dialoge. Anforderungen:
- **Latency:** P95 <800ms (NFR-001) für Interim-Transcripts (User Experience: natürlicher Dialog).
- **Accuracy:** WER (Word Error Rate) <10% für DACH-Dialekte (Standard-Deutsch, Österreichisch, Schweizerdeutsch).
- **Cost:** Budget ~$0.006/Minute (Deepgram Pricing); bei 5000 Calls/Tag à 3 min → ~$270k/Jahr.

**Problem:**
- **Deepgram Nova-2:** Beste Latency (<500ms P95), aber teurer ($0.0043/min Streaming).
- **Google Speech-to-Text:** Günstiger ($0.0024/min Streaming), aber höhere Latency (~1.2s P95) + komplexere Streaming-API.
- **Whisper API (OpenAI):** Höchste Accuracy (WER ~5%), aber Batch-only (keine Streaming) → ungeeignet für Duplex.

**Trade-off:** Latency vs. Cost vs. Accuracy.

## Decision

**Wir nutzen Deepgram Nova-2 als Primary STT mit kostenbasiertem Fallback:**

1. **Primary Provider: Deepgram Nova-2 Streaming**
   - WebSocket-basiert; Interim + Final Transcripts.
   - Modell: `nova-2-general` (optimiert für Conversational AI).
   - Language: `de` (DACH-Dialekte Auto-Detect).
   - Latency Target: P95 <500ms (gemessen ab Audio-Chunk bis Interim-Frame).

2. **Secondary Provider: Google Speech-to-Text v2 (Enhanced)**
   - Nur für **Cost-Optimization Tier** (Tenants mit hohem Call-Volume, niedrigerer Latency-Anforderung).
   - Streaming Recognition via gRPC.
   - Model: `telephony` (optimiert für Telefonie-Audio).
   - Latency: P95 ~1.2s (akzeptabel für weniger zeitkritische Calls).

3. **Routing-Logik (STT-Gateway):**
   - **Default (alle Calls):** Deepgram Nova-2.
   - **Tenant-Override:** Tenant-Config `stt_provider: google` (für Bulk-Calls mit Cost-Focus).
   - **Keine automatische Failover:** Bei Deepgram-Down → Call-Fail (statt schlechter UX mit 1.2s Latency).
     - Begründung: Latency-Degradation würde Dialog-Qualität zerstören (LLM-Loop braucht <1s Round-Trip).
   - **Metric:** `stt_provider_latency_seconds_p95{provider}` (Prometheus).

4. **Normalisierung (STT-Gateway → Orchestrator):**
   - Beide Provider liefern unterschiedliche Formate:
     - Deepgram: `{ "is_final": false, "channel": {...}, "alternatives": [...] }`
     - Google: `{ "results": [{"alternatives": [...], "is_final": false}] }`
   - STT-Gateway normalisiert zu einheitlichem Format:
     ```json
     {
       "type": "STT_INTERIM|STT_FINAL",
       "text": "...",
       "confidence": 0.95,
       "ts": "ISO8601",
       "provider": "deepgram|google"
     }
     ```

5. **Retry bei Transient Errors:**
   - WebSocket Disconnect → Reconnect mit Backoff (1s, 3s, 5s).
   - Nach 3 Fails → Call-Fail mit Outcome `TECHNICAL_FAILURE` (Event enthält `error_code="STT_UNAVAILABLE"` im Payload).

## Consequences

### Positive

- **Optimale Latency für Default-Case:** Deepgram <500ms P95 → natürlicher Dialog, hohe User-Satisfaction.
- **Cost-Flexibility:** Tenants mit >1000 Calls/Tag können zu Google wechseln (~45% Kostenersparnis).
- **Vendor Independence:** Zwei Provider → Verhandlungsposition bei Contract Renewals.
- **Einfaches Routing:** Kein komplexer Load Balancer; tenant-basierte Config.

### Negative

- **Kein Auto-Failover:** Bei Deepgram-Down → Calls stoppen (vs. Degraded UX mit Google).
  - Mitigation: Deepgram SLA 99.9%, Monitoring + PagerDuty Alert bei >5 Fails/Stunde.
- **Latency-Inkonsistenz bei Google:** Tenants mit Google-STT haben schlechtere UX (1.2s vs. 500ms).
  - Mitigation: Nur für explizite Tenant-Override; Default bleibt Deepgram.
- **Doppelte Integration:** Zwei SDKs (Deepgram WebSocket, Google gRPC) → +1 Woche Dev-Time.
- **WER-Varianz:** Deepgram WER ~8%, Google WER ~12% (DACH-Dialekte) → Google-Tenants haben mehr Missverständnisse.

## Alternatives Considered

**Alternative A: Nur Deepgram (Single-Provider)**
- ✅ Einfachste Lösung, beste Latency, konsistente UX.
- ❌ Keine Cost-Optimization; höhere Kosten bei Scale (5000 Calls/Tag → $270k/Jahr vs. $150k mit Google-Mix).
- **Rejected:** M3 akzeptiert Single-Provider; Post-M3 reevaluieren bei >10k Calls/Tag.

**Alternative B: Deepgram + Google Auto-Failover**
- ✅ Höhere Uptime.
- ❌ Latency-Degradation (500ms → 1200ms) zerstört Dialog-Qualität; LLM-Loop braucht <1s Round-Trip.
- **Rejected:** UX-Qualität wichtiger als Uptime; lieber Call-Fail als schlechte Konversation.

**Alternative C: Whisper API für Post-Call Verification**
- ✅ Höchste Accuracy (WER ~5%) → Post-Call Quality Checks.
- ❌ Batch-only (keine Streaming) → nicht für Duplex-Dialog.
- **Considered for Post-M3:** Whisper für Compliance-Audits (z.B. Disclosure-Verification); nicht für Live-STT.

**Alternative D: Self-Hosted Whisper (whisper.cpp)**
- ✅ Langfristig günstiger (~$0.001/min bei Self-Hosted GPU).
- ❌ Hoher Ops-Overhead (GPU-Cluster, Model-Updates, Latency-Tuning).
- **Rejected:** M3 Fokus auf Time-to-Market; reevaluieren Post-M3 bei >20k Calls/Tag.

## Open Questions

1. **Deepgram DACH-Dialekt Accuracy:** Wie ist WER für Schweizerdeutsch vs. Standard-Deutsch? → A/B-Test mit 100 Calls.
2. **Google gRPC Latency Optimization:** Kann Enhanced Model Latency auf <800ms reduziert werden (Tuning)? → Benchmark.
3. **Cost Monitoring:** Separate Dashboards für Deepgram vs. Google Spend pro Tenant? → Ja, Metric `stt_cost_usd_total{provider, tenant_id}`.

## Related Components

- **component-stt-tts** (Primary implementer: Deepgram/Google Adapter, WebSocket/gRPC Handling, Normalization).
- **component-orchestrator** (Consumer: Empfängt `STT_INTERIM/FINAL` Frames, triggert LLM).
- **Telephony Gateway** (Audio-Stream Quelle: RTP → WebSocket Bridge für STT).
