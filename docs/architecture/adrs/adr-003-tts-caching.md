---
adr_id: adr-003
title: "TTS Phrase Caching"
status: PROPOSED
date: 2025-10-18
deciders: [Architect, DevOps]
phase: M3
tickets: [TCK-021]
---

# ADR-003: TTS Phrase Caching

## Context

Autocalyst's M3 Voice Pipeline (Epic-03) nutzt TTS (Text-to-Speech) für AI-generierte Antworten. Anforderungen:
- **Latency:** P95 <600ms (NFR-001) für TTS-Synthese (gemessen ab LLM-Antwort bis Audio-Stream-Start).
- **Quality:** Natürliche Stimme, DACH-Deutsch, emotional nuanciert (Empathie bei Einwänden).
- **Cost:** Budget ~$0.30/Minute (ElevenLabs Pricing); bei 5000 Calls/Tag à 1.5 min TTS → ~$675k/Jahr.

**Problem:**
- **Redundante Synthese:** Viele Phrasen wiederholen sich (z.B. Disclosure: „Dieser Anruf wird von einer KI geführt", Greetings: „Guten Tag, mein Name ist...").
- **ElevenLabs Latency:** Turbo-v2 liefert zwar hohe Qualität, aber 400–600ms Latency (API-Call + Streaming-Start).
- **Cost-Explosion:** Ohne Caching würden 70% der TTS-Calls redundant sein (gleiche Phrasen).

**Opportunity:**
- Typische Call-Struktur: ~30% statische Phrasen (Disclosure, Greeting, Standard-Einwände), ~70% dynamische Antworten (RAG-basiert).
- Caching statischer Phrasen → Latency <50ms (S3 Fetch), Cost-Reduktion ~50%.

## Decision

**Wir implementieren TTS Phrase Caching mit S3-basiertem Audio-Store:**

1. **Cache-Strategie (Content-Addressable Storage):**
   - **Cache-Key:** SHA-256(`text + voice_id + model_id`)
     - Beispiel: `sha256("Guten Tag, mein Name ist Emma" + "elevenlabs_rachel_de" + "turbo-v2")` → `a3b2c1...`
   - **Cache-Hit:** Audio-Datei (MP3, 24kHz) aus S3 laden → <50ms P95.
   - **Cache-Miss:** ElevenLabs API aufrufen → Audio cachen (S3 PUT) → an Stream senden.

2. **Cache-Invalidierung:**
   - **TTL:** 90 Tage (Static Phrases ändern sich selten; Voice-Models stabil).
   - **Manual Purge:** Admin-Endpoint `DELETE /api/v1/tts/cache/{key}` bei Voice-Update.
   - **Metric:** `tts_cache_hit_ratio` (Target: >60% nach 1 Woche Warmup).

3. **Provider-Hierarchie (TTS-Gateway):**
   - **Primary:** ElevenLabs Turbo-v2 (Voice: `rachel_de`, natürlich, empathisch).
   - **Fallback (nur für Static Phrases):** Google TTS Standard (Voice: `de-DE-Neural2-C`).
     - Nur bei ElevenLabs-Down UND Cache-Miss.
     - Lower Quality, aber bessere Uptime (99.95% vs. ElevenLabs 99.5%).
   - **Fallback-Trigger:** 3 ElevenLabs-Fails innerhalb 60s → Switch zu Google für 10 min.

4. **Audio-Format:**
   - **Output:** MP3, 24kHz, Mono (Telephony-optimiert, ~2 KB/s).
   - **Cache-Storage:** S3 Bucket `autocalyst-tts-cache`, Lifecycle-Policy 90 Tage.
   - **Streaming:** Pre-signed S3 URLs (TTL 5 min) → Telephony Gateway fetcht via HTTP.

5. **Static Phrase Library (Pre-Warmed):**
   - Beim Service-Start: Top-20 Phrasen pre-cachen (Disclosure, Greetings, Standard-Einwände).
   - Config: `tts_static_phrases.yaml`:
     ```yaml
     phrases:
       - "Dieser Anruf wird von einer künstlichen Intelligenz geführt."
       - "Guten Tag, mein Name ist Emma von Autocalyst."
       - "Verstehe ich Sie richtig, dass..."
       - "Darf ich Ihnen einen Terminvorschlag machen?"
     ```
   - Pre-Warm Job: Deployed via Init-Container (K8s) → 20 Phrases × 400ms = 8s Startup-Delay.

## Consequences

### Positive

- **Latency-Reduktion:** Cache-Hits <50ms (vs. 400–600ms ElevenLabs) → 10× schneller für statische Phrasen.
- **Cost-Reduktion:** ~50% TTS-Cost-Savings bei 60% Cache-Hit-Rate (von $675k/Jahr → ~$340k/Jahr).
- **Improved Uptime:** Google-Fallback für statische Phrasen → Calls laufen durch auch bei ElevenLabs-Down.
- **Consistency:** Identische Phrasen klingen immer gleich (keine Voice-Variance bei API-Re-Calls).

### Negative

- **Cache-Storage Kosten:** S3 Storage ~$0.023/GB/Monat; angenommen 10k unique Phrases à 30s à 2 KB/s → ~600 MB → $0.01/Monat (vernachlässigbar).
- **Cache-Invalidierung Komplexität:** Voice-Model-Updates erfordern manuelles Purge (kein Auto-Invalidate).
- **Cold-Start Latency:** Erste Calls haben Cache-Misses → gleiche Latency wie ohne Cache (400–600ms); Warmup nach 1 Woche.
- **S3 Fetch Latency-Varianz:** P99 ~200ms bei S3-Slowdown (vs. P95 <50ms); Monitoring via `tts_cache_fetch_latency_seconds`.

## Alternatives Considered

**Alternative A: Kein Caching (Always-On ElevenLabs)**
- ✅ Einfachste Lösung, keine Cache-Logik.
- ❌ 50% höhere Kosten ($675k vs. $340k), konstant 400–600ms Latency (auch für redundante Phrasen).
- **Rejected:** Cost-Savings + Latency-Improvement rechtfertigen Cache-Komplexität.

**Alternative B: Redis-basiertes Caching (statt S3)**
- ✅ Noch niedrigere Latency (<10ms für Cache-Hits).
- ❌ Redis Memory teurer als S3 Storage (~$50/GB/Monat vs. $0.023/GB/Monat); 10k Phrases = 600 MB → $30/Monat (vs. $0.01 S3).
- ❌ Redis Eviction bei Memory-Pressure → unpredictable Cache-Hits.
- **Rejected:** S3 Latency <50ms akzeptabel; Cost-Effizienz wichtiger.

**Alternative C: CDN-basiertes Caching (CloudFront + S3)**
- ✅ Globale Edge-Locations → <20ms Latency (näher zu Telephony-Gateway).
- ❌ Overkill für M3 (alle Calls in EU-Central-1); CloudFront-Kosten +$50/Monat.
- **Considered for Post-M3:** Bei Multi-Region Deployment (US, APAC).

**Alternative D: Pre-Generate alle Phrasen (Offline)**
- ✅ Zero Runtime TTS-Calls für statische Phrasen.
- ❌ Inflexibel: Neue Phrasen erfordern Deployment; keine dynamischen Einwände-Variationen.
- **Rejected:** Hybride Lösung besser (Static Pre-Warmed + Dynamic On-Demand).

## Open Questions

1. **Cache-Hit-Rate Prognose:** Erreichen wir >60% nach 1 Woche? → A/B-Test mit 500 Calls.
2. **Voice-Model Stability:** Wie oft updated ElevenLabs `turbo-v2` Voice-Models? → Impact auf Cache-Invalidierung.
3. **S3 Transfer Costs:** Bei 5000 Calls/Tag à 60% Cache-Hits à 30s à 60 KB → 3000 × 60 KB = 180 MB/Tag → $0.09/Tag Egress (vernachlässigbar?).

## Related Components

- **component-stt-tts** (Primary implementer: TTS-Gateway mit Cache-Layer, S3-Integration, ElevenLabs/Google Adapter).
- **component-orchestrator** (Consumer: Ruft TTS-Gateway mit `text` auf, erhält Audio-URL).
- **S3 Bucket `autocalyst-tts-cache`** (Storage: MP3 Audio-Dateien, Lifecycle-Policy 90 Tage).
