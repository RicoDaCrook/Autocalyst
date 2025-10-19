---
component_id: component-stt-tts
title: "Architecture Component: STT/TTS Service"
phase: M3
tickets: [TCK-021]
status: DRAFT
dependencies: []
related_adrs: [adr-002, adr-003]
---

# Component: STT/TTS Service (Deepgram + ElevenLabs/Google)

## 1. Responsibility
Kapselt Speech-to-Text (STT) und Text-to-Speech (TTS) für Echtzeit-Telefonie. Bietet Low-latency Streaming-Schnittstellen, normalisiert Provider-Antworten (Hypothesen/Final), unterstützt Phrase-Caching (Disclosure/Intro) und stellt Metriken bereit (p95 Latenz).

## 2. Providers & Mode
- **STT Primary:** Deepgram (Realtime WS, interim + final)
- **STT Fallback:** Google STT (Post-M3, ADR-002)
- **TTS Primary:** ElevenLabs (REST, streaming/chunked)
- **TTS Fallback:** Google TTS (stabil, höhere Latenz)
- **Mode:** Realtime Duplex (Telefonie-Bridge via Orchestrator)

## 3. Contracts (Service-intern)

**3.1 STT (WebSocket)**
- `WS /api/v1/stt/stream`
  - Client → Server: binäre Audio-Frames (PCM 16-bit, 8/16 kHz), Header: `{ "call_id":"uuid","lang":"de-DE" }`
  - Server → Client: JSON Frames
    - Interim: `{ "type":"interim","text":"...", "confidence":0.78, "ts":"ISO8601" }`
    - Final:   `{ "type":"final","text":"...", "confidence":0.92, "ts":"ISO8601" }`
    - Error:   `{ "type":"error","code":"UPSTREAM_FAIL","detail":"..." }`

**3.2 TTS (HTTP)**
- `POST /api/v1/tts/synthesize`
  - Req: `{ "call_id":"uuid","voice":"de_female_1","text":"...", "cache":true }`
  - Rsp: `{ "audio_url":"signed://...","duration_ms":1234,"cache_hit":true }`
- `GET /api/v1/tts/audio/{id}`
  - Streamt Audio-Bytes (MIME `audio/mpeg` oder `audio/wav`)

**3.3 Events → Orchestrator**
- `STT_INTERIM`, `STT_FINAL`, `TTS_READY`, `TTS_CACHE_HIT`, `TTS_ERROR`, `STT_ERROR`
- Minimale Felder: `{ "call_id","ts","payload" }`

## 4. Sequence (Realtime Happy Path)
1. Orchestrator öffnet `WS /stt/stream` und beginnt Audio-Frames zu senden.
2. STT liefert `STT_INTERIM` Frames (200–400 ms), priorisiert Streaming.
3. Bei Sprecher-Pause sendet STT `STT_FINAL` mit hoher Confidence.
4. Orchestrator generiert Antwortprompt → `POST /tts/synthesize`.
5. TTS prüft Cache → bei Treffer `TTS_READY (cache_hit=true)` in <100 ms.
6. Audio wird an Telephony-Gateway ausgespielt; Zyklus wiederholt sich.
