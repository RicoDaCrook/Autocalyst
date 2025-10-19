# CHANGELOG — Autocalyst Documentation

## 2025-10-19 — Consistency & Schema Alignment

### Event Schema Standardization
- **event-schema-v1.md**: Added `slot_start` and `slot_end` fields to Event Fields (Section 2)
- **event-schema-v1.md**: Updated `CONNECTED_QUALIFIED_BOOKED` outcome to mandate `slot_start` and `slot_end`
- **event-schema-v1.md**: Updated `BOOKING_CREATED` event type to include slot timing fields
- **event-schema-v1.md**: Updated KPI #6.5 (CR-004: 48h Lead-Time Compliance) to use `(slot_start - T(Booking) >= INTERVAL '48 hours')` formula instead of leadIngestionTs-based calculation
- **event-schema-v1.md**: Updated Example 1 (CONNECTED_QUALIFIED_BOOKED) to include slot_start/slot_end fields

### Outcome Token Cleanup
- **epic-05-compliance-dnc-disclosure.md**: Removed `OPTOUT_REQUESTED` event reference, replaced with process description
- **epic-05-compliance-dnc-disclosure.md**: Confirmed all outcome tokens use `OPT_OUT` (not `OPTOUT_DURING_CALL`)
- **adr-002-stt-routing.md**: Replaced `STT_UNAVAILABLE` outcome with `TECHNICAL_FAILURE`, added `error_code="STT_UNAVAILABLE"` in event payload note

### Architecture Documentation
- **ADR-001**: Multi-Provider Telephony Redundancy (Twilio Primary + Vonage Secondary, 101 lines)
- **ADR-002**: Multi-Provider STT Routing (Deepgram Nova-2 Primary + Google Secondary, 120 lines)
- **ADR-003**: TTS Phrase Caching (S3-based, SHA-256 keys, 90-day TTL, 118 lines)
- **ADR-004**: LLM Prompt Engineering vs. Fine-Tuning (Few-Shot with GPT-4-Turbo, 128 lines)
- **ADR-005**: Calendar Integration Strategy (Dual-Provider with ICS-Fallback, Server-Side 48h-Guardrails, 138 lines)

### PRD & Component Documentation
- **epic-03-telephony-voice-pipeline.md**: Complete M3 telephony integration spec (13 sections)
- **epic-04-calendar-integration.md**: Calendar booking with 48h-Rule enforcement (12 sections)
- **epic-05-compliance-dnc-disclosure.md**: DNC, Disclosure, Opt-Out compliance (12 sections)
- **component-orchestrator.md**: State machine with 7 phases, REST API contracts
- **component-telephony-gateway.md**: Twilio/Vonage adapter, normalized call states
- **component-stt-tts.md**: Deepgram/Google STT + ElevenLabs/Google TTS integration
- **component-calendar-integration.md**: OAuth2, Webhooks, ICS fallback (4 sections)
- **compliance-policies.md**: CR-002/003/004/006 mechanisms with enforcement points (5 sections, 486 lines)
- **event-schema-v1.md**: Single Source of Truth for all events, KPIs, outcomes (7 sections, 324 lines)

### Status
- **Phase 2 Document Sharding**: ✅ COMPLETE (14 of 14 files filled)
- **M3-Relevant Architecture**: ✅ COMPLETE (5 ADRs, 4 components, 3 epics, 2 reference docs)
- **Schema Consistency**: ✅ VERIFIED (all outcome tokens aligned, slot fields propagated)

---

## Version Control
- All documents follow frontmatter versioning (DRAFT → FINAL)
- Event Schema v1 is FINAL (no breaking changes without v2 migration)
- ADRs are PROPOSED (pending M3 implementation feedback)
