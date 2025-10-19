---
adr_id: adr-004
title: "LLM Prompt Engineering vs. Fine-Tuning"
status: PROPOSED
date: 2025-10-18
deciders: [Architect, AI/ML Lead]
phase: M3
tickets: [TCK-022]
---

# ADR-004: LLM Prompt Engineering vs. Fine-Tuning

## Context

Autocalyst's M3 Orchestrator (Epic-03) nutzt LLMs für Duplex-Dialoge. Anforderungen:
- **Conversational Quality:** Natürliche Dialoge, Einwand-Behandlung, Empathie (User-Satisfaction >80%).
- **Compliance:** RAG-basierte Antworten (FR-008: max. 2 Quellen-Zitate), Opt-Out-Intent-Erkennung (FR-009).
- **Latency:** P95 <1.0s für LLM-Antwort (NFR-001) → E2E-Dialog <2.5s (STT 0.5s + LLM 1.0s + TTS 0.6s).
- **Cost:** Budget ~$0.006/Call (GPT-4-Turbo: $0.01/1k Input-Tokens, $0.03/1k Output-Tokens); bei 5000 Calls/Tag à 3k Tokens → ~$450/Tag = $165k/Jahr.

**Trade-off:**
- **Prompt Engineering (Zero-Shot/Few-Shot):** Schnell iterierbar, keine Training-Kosten, aber weniger konsistent.
- **Fine-Tuning:** Höhere Konsistenz, potentiell günstigere Inference, aber langsamer Iteration-Cycle (+2 Wochen pro Tune).

**Problem:**
- **Prompt-Drift:** Bei komplexen Dialogen (Einwände, Multi-Turn) driftet GPT-4 manchmal ab (z.B. zu salesy, ignoriert Quellen).
- **Token-Cost:** Lange System-Prompts (2k Tokens) + RAG-Context (1k Tokens) → hohe Input-Kosten (~$0.03/Call nur für Prompt).
- **Fine-Tuning Risk:** Trainingszeit 2 Wochen, keine Garantie für bessere Performance, schwer reversibel.

## Decision

**Wir nutzen Prompt Engineering (Few-Shot) mit strukturierten System-Prompts für M3:**

1. **System-Prompt-Struktur (2-Shot Learning):**
   ```
   Role: Du bist Emma, eine KI-Assistentin von Autocalyst. Deine Aufgabe ist es...

   Constraints:
   - IMMER Quellen zitieren (max. 2): „Laut [Quelle], ..."
   - Bei Opt-Out: sofort Intent setzen, kein Überreden.
   - Empathisch bei Einwänden: „Ich verstehe, dass..."

   RAG-Context:
   {{ tenant_knowledge_base }}

   Examples:
   User: "Ich habe keine Zeit."
   Assistant: "Ich verstehe, dass Sie aktuell keine Zeit haben. Darf ich..."

   User: "Streichen Sie mich aus der Liste."
   Assistant: "Selbstverständlich. Sie werden nicht mehr kontaktiert."
   ```

2. **Prompt-Template per Phase (Orchestrator):**
   - **QUALIFICATION Phase:** Focus auf Einwand-Behandlung, RAG-Zitate.
   - **BOOKING Phase:** Focus auf Slot-Confirmation, 48h-Rule-Erklärung.
   - **Templates stored:** `prompts/qualification.jinja2`, `prompts/booking.jinja2`.

3. **RAG-Integration (Pinecone Vector DB):**
   - Tenant Knowledge Base → Embeddings (OpenAI `text-embedding-3-small`).
   - Top-2 Retrieval (Cosine Similarity >0.7) → Injected in System-Prompt.
   - Fallback bei <0.7: „Dazu habe ich aktuell keine Information. Darf ich Sie..."

4. **Opt-Out Intent Recognition (Structured Output):**
   - GPT-4 Function-Calling: `detect_opt_out(text) -> {intent: bool, confidence: float}`
   - Threshold: Confidence ≥0.8 → Opt-Out triggern (epic-05).
   - Bei 0.6–0.8: Rückfrage: „Möchten Sie wirklich keine weiteren Informationen?"

5. **Model-Selection:**
   - **Primary:** GPT-4-Turbo (gpt-4-0125-preview) → beste Qualität, Latency ~800ms P95.
   - **Fallback (Cost-Optimization):** GPT-3.5-Turbo (für simple Qualification Calls, Tenant-Override).
   - **No Fine-Tuning in M3:** Reevaluate Post-M3 nach 10k Calls (Daten für Fine-Tune).

6. **Monitoring & A/B-Testing:**
   - Metric: `llm_response_quality_score` (Human-in-Loop Rating 1–5, Sample 5% Calls).
   - A/B-Test: Prompt-Variation A vs. B (50/50 Split) → Weekly Review.

## Consequences

### Positive

- **Schnelle Iteration:** Prompt-Änderungen deployen in <1h (vs. 2 Wochen Fine-Tuning).
- **Keine Training-Kosten:** Zero-Shot/Few-Shot → kein GPU-Cluster, keine Labeling-Kosten.
- **Flexibilität:** Prompt-Templates per Tenant anpassbar (z.B. Dealer-spezifische Tonalität).
- **Reversibilität:** Schlechte Prompts sofort rückgängig machen (Git-Rollback).

### Negative

- **Höhere Token-Kosten:** 2k Tokens System-Prompt + 1k RAG → ~$0.03/Call Input (vs. Fine-Tuned Model ~$0.01/Call).
- **Konsistenz-Risiko:** Few-Shot weniger zuverlässig als Fine-Tuning (GPT-4 Variance ~5% bei Edge-Cases).
- **Latency bei langen Prompts:** 2k Tokens Input → +200ms Latency (vs. kürzere Fine-Tuned Prompts).
- **RAG-Dependency:** Pinecone-Down → keine Quellen → Dialog-Qualität sinkt (Mitigation: Redis-Cache für Top-100 FAQs).

## Alternatives Considered

**Alternative A: Fine-Tuning GPT-3.5-Turbo (Supervised)**
- ✅ Höhere Konsistenz, günstigere Inference (~$0.01/Call vs. $0.03).
- ❌ Training-Zeit 2 Wochen, Labeling 1k Calls (~$2k Cost), schwer zu iterieren.
- ❌ Risiko: Fine-Tune verschlechtert Performance (Overfitting).
- **Rejected:** M3 Fokus auf Time-to-Market; Post-M3 mit echten Call-Daten reevaluieren.

**Alternative B: Claude-3-Opus (Anthropic)**
- ✅ Bessere Instruction-Following (weniger Drift), ähnliche Latency.
- ❌ Teurer (~$0.015/1k Input vs. GPT-4 $0.01), keine Function-Calling (Opt-Out Intent schwieriger).
- **Considered for Post-M3:** A/B-Test Claude vs. GPT-4 bei 1k Calls.

**Alternative C: Open-Source LLM (Mistral-7B, Llama-3)**
- ✅ Langfristig günstiger (~$0.001/Call bei Self-Hosted).
- ❌ Latency >2s (ohne GPU-Cluster), schlechtere Conversational Quality (WER-like Metric).
- **Rejected:** M3 braucht Produktions-Qualität; Self-Hosted Post-M3 bei >20k Calls/Tag.

**Alternative D: Hybrid (GPT-4 + Fine-Tuned Fallback)**
- ✅ Best of Both: GPT-4 für komplexe Dialoge, Fine-Tuned 3.5 für simple Flows.
- ❌ Doppelte Komplexität (zwei Models, Routing-Logik), schwer zu debuggen.
- **Considered for Post-M3:** Nach 10k Calls Daten sammeln → Fine-Tune 3.5 für Standard-Qualification.

## Open Questions

1. **Prompt-Drift Rate:** Wie oft driftet GPT-4 bei langen Dialogen (>5 Turns)? → Measure bei 500 Calls.
2. **RAG-Cache Hit-Rate:** Können wir Top-100 FAQs in Redis cachen → Pinecone-Down Mitigation? → Benchmark.
3. **Fine-Tuning ROI:** Nach 10k Calls: Wie viel Cost-Savings bringt Fine-Tuning vs. höhere Konsistenz? → Post-M3 Analyse.

## Related Components

- **component-orchestrator** (Primary implementer: Prompt-Templates, RAG-Integration, LLM-API-Calls, Opt-Out Intent Detection).
- **Pinecone Vector DB** (RAG Knowledge Base: Tenant-specific Embeddings, Top-2 Retrieval).
- **Event Store** (Logging: LLM-Prompts + Responses für Post-M3 Fine-Tuning Daten).
