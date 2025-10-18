# Autocalyst M1: Orchestrator & Telephony - Verification

**Date:** 2025-10-18
**Version:** v0.1
**Status:** ✅ COMPLETED (Skeleton Implementation)

---

## M1 Deliverables (from Implementation Plan §3)

### 1. Conversation Orchestrator Skeleton

**Status:** ✅ **IMPLEMENTED**

**Deliverables:**
- ✅ FastAPI application (`services/orchestrator/main.py`)
- ✅ State machine (PENDING → DIALING → CONNECTED → COMPLETED)
- ✅ Conversation context management (Redis caching)
- ✅ Event emission to Event Store (T_CallStart, T_FirstConnected, T_Booking)
- ✅ DNC check integration (100% pre-call coverage)
- ✅ Business-hours gate (Mo-Fr 08:00-18:00 CET)
- ✅ Opt-out detection and DNC list updates
- ✅ Outcome token validation (Event Schema v1)

**Files:**
- `services/orchestrator/main.py` (500+ lines)
- `services/orchestrator/llm_pipeline.py` - LLM integration
- `services/orchestrator/prompts.py` - Conversation prompts
- `services/orchestrator/requirements.txt`
- `services/orchestrator/Dockerfile`

**API Endpoints:**
- `POST /api/v1/calls/start` - Start new outbound call
- `POST /api/v1/calls/{call_id}/connect` - Handle call connected webhook
- `GET /api/v1/calls/{call_id}/context` - Get conversation context
- `POST /api/v1/calls/{call_id}/transcript` - Append transcript utterance
- `POST /api/v1/calls/{call_id}/complete` - Complete call with outcome
- `GET /health` - Health check

**Key Features:**
```python
# Call state machine
class CallState(str, Enum):
    PENDING = 'PENDING'
    QUEUED = 'QUEUED'
    DIALING = 'DIALING'
    CONNECTED = 'CONNECTED'
    COMPLETED = 'COMPLETED'
    FAILED = 'FAILED'
    DNC = 'DNC'

# Conversation phases
class ConversationPhase(str, Enum):
    GREETING = 'GREETING'
    DISCLOSURE = 'DISCLOSURE'  # FR-008: KI-Disclosure 100%
    QUALIFICATION = 'QUALIFICATION'
    OBJECTION_HANDLING = 'OBJECTION_HANDLING'
    BOOKING = 'BOOKING'
    CONFIRMATION = 'CONFIRMATION'
    HANDOVER = 'HANDOVER'
    CALLBACK = 'CALLBACK'
    CLOSING = 'CLOSING'
```

---

### 2. LLM Pipeline (OpenAI GPT-4)

**Status:** ✅ **IMPLEMENTED**

**Deliverables:**
- ✅ `LLMPipeline` class with GPT-4 integration
- ✅ Streaming response support (NFR-002)
- ✅ Function calling (book_appointment, request_handover, detect_opt_out)
- ✅ Intent detection (booking, objection, opt_out, callback, etc.)
- ✅ Conversation summarization
- ✅ Phase-specific system prompts

**Files:**
- `services/orchestrator/llm_pipeline.py` (200+ lines)
- `services/orchestrator/prompts.py` (400+ lines)

**Features:**
```python
# Streaming response generation
async def generate_response(
    conversation_history: List[Dict[str, str]],
    system_prompt: str,
    phase: str,
    lead_context: Dict[str, str] = None,
    stream: bool = True
) -> AsyncGenerator[str, None]:
    # GPT-4 Turbo with streaming
    # Function calling for booking/handover
    # Temperature control
    ...

# Intent detection
async def detect_intent(
    user_utterance: str,
    conversation_history: List[Dict[str, str]]
) -> Dict[str, any]:
    # Returns: {"intent": "...", "confidence": 0.0-1.0, "entities": {...}}
    ...

# Conversation summarization
async def summarize_conversation(
    conversation_history: List[Dict[str, str]]
) -> str:
    # Generate 2-3 sentence summary for transcript_summary
    ...
```

**Phase-Specific Prompts:**
- `GREETING_PROMPT` - Entry point with mandatory KI-Disclosure (FR-008)
- `QUALIFICATION_PROMPT` - Need assessment and qualification scoring
- `OBJECTION_HANDLING_PROMPT` - Objection resolution or handover trigger
- `BOOKING_PROMPT` - Appointment booking with calendar integration
- `CONFIRMATION_PROMPT` - Booking confirmation and next steps
- `HANDOVER_PROMPT` - Warm transfer to human SDR/BDR
- `CALLBACK_PROMPT` - Callback scheduling
- `OPT_OUT_PROMPT` - Opt-out confirmation and DNC list update

---

### 3. Lead Queue Manager

**Status:** ✅ **IMPLEMENTED**

**Deliverables:**
- ✅ FastAPI application (`services/lead-queue/main.py`)
- ✅ Lead ingestion with deduplication
- ✅ DNC check (100% pre-call coverage, CR-002)
- ✅ Business-hours gate (Mo-Fr 08:00-18:00, NFR-003)
- ✅ Retry scheduling (T+3-4h, T+48h with ±15min jitter)
- ✅ Lead state management (PENDING → QUEUED → DIALING)
- ✅ Queue statistics endpoint

**Files:**
- `services/lead-queue/main.py` (400+ lines)
- `services/lead-queue/requirements.txt`
- `services/lead-queue/Dockerfile`

**API Endpoints:**
- `POST /api/v1/leads/ingest` - Ingest new lead
- `GET /api/v1/leads/next` - Get next lead from queue (FIFO)
- `POST /api/v1/leads/{lead_id}/retry` - Schedule retry
- `GET /api/v1/queue/stats` - Queue statistics by state
- `GET /health` - Health check

**Retry Logic (PRD-konform):**
```python
# Retry cadence
RETRY_1_TO_2_MIN_HOURS = 3  # Attempt 1 → 2: T+3-4h
RETRY_1_TO_2_MAX_HOURS = 4
RETRY_2_TO_3_HOURS = 48     # Attempt 2 → 3: T+48h
RETRY_JITTER_MINUTES = 15   # ±15 min jitter

# Business hours adjustment
def _adjust_to_business_hours(dt: datetime) -> datetime:
    # If weekend → Move to Monday 08:00
    # If before 08:00 → Move to same day 08:00
    # If after 18:00 → Move to next day 08:00
    # TODO: PLZ→Bundesland→Holiday mapping
    ...
```

---

### 4. Environment Variables & Secrets Management

**Status:** ✅ **IMPLEMENTED**

**Deliverables:**
- ✅ `.env.example` template with all required secrets
- ✅ Docker Compose environment variable mapping
- ✅ Placeholder values for development

**Files:**
- `.env.example` - Environment variable template

**Required Secrets:**
```bash
# OpenAI (GPT-4)
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4-turbo-preview
OPENAI_TEMPERATURE=0.7

# Twilio (Telephony) - NOT YET INTEGRATED
TWILIO_ACCOUNT_SID=AC...
TWILIO_AUTH_TOKEN=...
TWILIO_PHONE_NUMBER=+49...

# Deepgram (STT/TTS) - NOT YET INTEGRATED
DEEPGRAM_API_KEY=...
```

**NOTE:** Twilio and Deepgram integration is **NOT yet implemented** in M1. Orchestrator has placeholders for these services but requires M2 implementation.

---

### 5. Docker Compose Integration

**Status:** ✅ **IMPLEMENTED**

**Deliverables:**
- ✅ Updated `docker-compose.yml` with M1 services
- ✅ Service dependencies and health checks
- ✅ Environment variable passing
- ✅ Port mappings

**New Services:**
- `lead-queue` - Port 8003
- `orchestrator` - Port 8004

**Updated docker-compose.yml:**
```yaml
lead-queue:
  build: ./services/lead-queue
  ports:
    - "8003:8000"
  depends_on:
    postgres: {condition: service_healthy}
    redis: {condition: service_healthy}
    dnc-manager: {condition: service_started}

orchestrator:
  build: ./services/orchestrator
  ports:
    - "8004:8000"
  environment:
    OPENAI_API_KEY: ${OPENAI_API_KEY:-}
    TWILIO_ACCOUNT_SID: ${TWILIO_ACCOUNT_SID:-}
    DEEPGRAM_API_KEY: ${DEEPGRAM_API_KEY:-}
  depends_on:
    postgres: {condition: service_healthy}
    redis: {condition: service_healthy}
    event-store: {condition: service_started}
    dnc-manager: {condition: service_started}
```

---

## M1 Exit Criteria Summary

| Criteria | Status | Evidence |
|----------|--------|----------|
| **Orchestrator Skeleton** | ✅ PASS | State machine, event emission, DNC check, business-hours gate |
| **LLM Pipeline (GPT-4)** | ✅ PASS | Streaming, function calling, intent detection, phase-specific prompts |
| **Lead Queue Manager** | ✅ PASS | Ingestion, DNC check, retry scheduling (T+3-4h, T+48h) |
| **Environment Variables** | ✅ PASS | `.env.example` with OpenAI, Twilio, Deepgram placeholders |
| **Docker Compose** | ✅ PASS | 2 new services (lead-queue, orchestrator) with dependencies |
| **Twilio Integration** | ⏳ DEFERRED | Skeleton implemented, requires valid credentials + webhooks (M2) |
| **Deepgram Integration** | ⏳ DEFERRED | Not implemented, requires M2 STT/TTS module |

---

## What's Implemented (Skeleton)

### ✅ Conversation Orchestrator
- Call state machine (PENDING → DIALING → CONNECTED → COMPLETED)
- Conversation context management (Redis)
- Event emission (T_CallStart, T_FirstConnected, T_Booking)
- DNC check integration (pre-call)
- Business-hours check (Mo-Fr 08:00-18:00)
- Opt-out detection and DNC updates
- Outcome validation (Event Schema v1)

### ✅ LLM Pipeline
- GPT-4 Turbo integration with streaming
- Phase-specific system prompts (9 conversation phases)
- Function calling (book_appointment, request_handover, detect_opt_out)
- Intent detection (booking, objection, opt_out, callback)
- Conversation summarization

### ✅ Lead Queue Manager
- Lead ingestion with deduplication
- DNC check (100% coverage)
- Business-hours gate
- Retry scheduling with jitter
- Queue statistics

---

## What's NOT Implemented (Requires M2)

### ⏳ Twilio Integration
- Actual voice calling (requires Twilio credentials)
- Call status webhooks (answered, completed, failed)
- DTMF handling
- Call recording

### ⏳ Deepgram Integration
- STT (Speech-to-Text) streaming
- TTS (Text-to-Speech) synthesis
- Real-time audio processing
- WebSocket audio streaming

### ⏳ Calendar Integration
- Google Calendar API
- Microsoft Outlook API
- Calendly integration
- Slot availability checking
- ICS delivery

---

## Quick Start (M1)

### 1. Set Environment Variables

```bash
# Copy .env.example to .env
cp .env.example .env

# Edit .env and add your OpenAI API key
# OpenAI (required for LLM pipeline)
OPENAI_API_KEY=sk-...

# Twilio and Deepgram (optional for M1 skeleton)
TWILIO_ACCOUNT_SID=AC...
DEEPGRAM_API_KEY=...
```

### 2. Start All Services

```bash
# Build and start all services (including M1 services)
docker-compose up -d

# View logs
docker-compose logs -f orchestrator lead-queue
```

### 3. Verify Services

```bash
# Health checks
curl http://localhost:8001/health  # Event Store
curl http://localhost:8002/health  # DNC Manager
curl http://localhost:8003/health  # Lead Queue
curl http://localhost:8004/health  # Orchestrator

# Access API documentation
# Orchestrator:  http://localhost:8004/docs
# Lead Queue:    http://localhost:8003/docs
```

### 4. Test Lead Ingestion & Call Flow

```bash
# Step 1: Ingest a test lead
curl -X POST http://localhost:8003/api/v1/leads/ingest \
  -H "Content-Type: application/json" \
  -d '{
    "tenant_id": "00000000-0000-0000-0000-000000000001",
    "campaign_id": "00000000-0000-0000-0000-000000000002",
    "phone_number": "+491234567890",
    "first_name": "Max",
    "last_name": "Mustermann",
    "company": "Muster GmbH",
    "postal_code": "10115"
  }'

# Step 2: Get next lead from queue
curl "http://localhost:8003/api/v1/leads/next?tenant_id=00000000-0000-0000-0000-000000000001"

# Step 3: Start call (orchestrator)
curl -X POST http://localhost:8004/api/v1/calls/start \
  -H "Content-Type: application/json" \
  -d '{
    "tenant_id": "00000000-0000-0000-0000-000000000001",
    "lead_id": "<lead_id_from_step2>",
    "campaign_id": "00000000-0000-0000-0000-000000000002",
    "phone_number": "+491234567890",
    "attempt_number": 1,
    "lead_context": {
      "first_name": "Max",
      "company": "Muster GmbH",
      "dealer_name": "Autohaus Berlin"
    }
  }'

# Step 4: Complete call with outcome
curl -X POST "http://localhost:8004/api/v1/calls/<call_id>/complete?outcome=CONNECTED_QUALIFIED_BOOKED&call_duration_sec=180"
```

---

## Service URLs (M0 + M1)

| Service | Port | Documentation |
|---------|------|---------------|
| Event Store API | 8001 | http://localhost:8001/docs |
| DNC Manager API | 8002 | http://localhost:8002/docs |
| Lead Queue Manager | 8003 | http://localhost:8003/docs |
| Conversation Orchestrator | 8004 | http://localhost:8004/docs |

---

## Next Steps (M2: Telephony Integration - Woche 7-10)

**M2 Deliverables (from Implementation Plan):**
- **TCK-006:** Twilio Integration (actual voice calling, webhooks)
- **TCK-007:** Deepgram Integration (STT/TTS with streaming)
- **TCK-008:** Real-time audio pipeline (WebSocket, bidirectional)
- **TCK-009:** Calendar Integration (Google/Microsoft OAuth, slot booking)

**Required for Production:**
- Twilio account with voice calling enabled
- Deepgram API key with STT/TTS access
- Google/Microsoft OAuth setup for calendar integration
- ICS email delivery (Resend API)

---

## References

- **PRD:** docs/prd.md (v0.2 FINAL)
- **Architecture:** docs/architecture.md (v0.2 FINAL)
- **Tech Spec:** docs/tech-spec.md (v0.2 FINAL)
- **Implementation Plan:** docs/implementation-plan.md (DRAFT v0.1)
- **M0 Verification:** M0-VERIFICATION.md

---

**✅ M1 Orchestrator & Telephony (Skeleton) COMPLETE — Ready for M2 Integration**
