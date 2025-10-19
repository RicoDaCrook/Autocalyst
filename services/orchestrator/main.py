"""
Autocalyst Conversation Orchestrator (M1)
Source: docs/tech-spec.md Â§1.1 (Orchestrator Engine)
Version: v0.1

Responsibilities:
- State machine for call flow (PENDING â†’ DIALING â†’ CONNECTED â†’ COMPLETED)
- LLM pipeline orchestration (prompt assembly, streaming)
- STT/TTS coordination
- Event emission to Event Store
- Calendar slot booking via Calendar Integration API
- Handover triggering
"""

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field, validator
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from uuid import UUID, uuid4
from enum import Enum
import asyncpg
import redis.asyncio as aioredis
import httpx
import os
import json
import asyncio

app = FastAPI(title="Autocalyst Conversation Orchestrator", version="0.1.0")

# Database and Redis connection pools
db_pool = None
redis_client = None

# Service URLs
EVENT_STORE_URL = os.getenv('EVENT_STORE_URL', 'http://localhost:8001')
DNC_MANAGER_URL = os.getenv('DNC_MANAGER_URL', 'http://localhost:8002')
CALENDAR_API_URL = os.getenv('CALENDAR_API_URL', 'http://localhost:8003')

# LLM Configuration
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY', '')
OPENAI_MODEL = os.getenv('OPENAI_MODEL', 'gpt-4-turbo-preview')
OPENAI_TEMPERATURE = float(os.getenv('OPENAI_TEMPERATURE', '0.7'))

# Twilio Configuration
TWILIO_ACCOUNT_SID = os.getenv('TWILIO_ACCOUNT_SID', '')
TWILIO_AUTH_TOKEN = os.getenv('TWILIO_AUTH_TOKEN', '')
TWILIO_PHONE_NUMBER = os.getenv('TWILIO_PHONE_NUMBER', '')

# Deepgram Configuration
DEEPGRAM_API_KEY = os.getenv('DEEPGRAM_API_KEY', '')


class CallState(str, Enum):
    """Call state machine (FR-002, FR-003)"""
    PENDING = 'PENDING'
    QUEUED = 'QUEUED'
    DIALING = 'DIALING'
    CONNECTED = 'CONNECTED'
    COMPLETED = 'COMPLETED'
    FAILED = 'FAILED'
    DNC = 'DNC'


class ConversationPhase(str, Enum):
    """Conversation flow phases"""
    GREETING = 'GREETING'
    DISCLOSURE = 'DISCLOSURE'  # FR-008: KI-Disclosure 100%
    QUALIFICATION = 'QUALIFICATION'
    OBJECTION_HANDLING = 'OBJECTION_HANDLING'
    BOOKING = 'BOOKING'
    CONFIRMATION = 'CONFIRMATION'
    HANDOVER = 'HANDOVER'  # FR-010: Warm-Handover
    CALLBACK = 'CALLBACK'
    CLOSING = 'CLOSING'


class StartCallRequest(BaseModel):
    """Request to start a new call"""
    tenant_id: UUID
    lead_id: UUID
    campaign_id: UUID
    phone_number: str = Field(..., pattern=r'^\+[1-9]\d{1,14}$')  # E.164
    attempt_number: int = Field(..., ge=1, le=3)
    lead_context: Optional[Dict[str, Any]] = None  # First name, company, etc.


class StartCallResponse(BaseModel):
    """Response from starting a call"""
    call_id: UUID
    state: CallState
    message: str


class ConversationContext(BaseModel):
    """Conversation context maintained during call"""
    call_id: UUID
    tenant_id: UUID
    lead_id: UUID
    campaign_id: UUID
    phone_number: str
    attempt_number: int

    state: CallState
    phase: ConversationPhase

    # Conversation state
    transcript: List[Dict[str, str]] = []  # [{"role": "user"/"assistant", "content": "..."}]
    detected_objections: List[str] = []
    qualification_score: Optional[float] = None  # 0.0-1.0
    booking_intent_detected: bool = False
    handover_requested: bool = False
    opt_out_detected: bool = False

    # Timestamps (Event Schema v1)
    T_CallStart: Optional[datetime] = None
    T_FirstConnected: Optional[datetime] = None
    T_Booking: Optional[datetime] = None

    # Lead context
    lead_first_name: Optional[str] = None
    lead_company: Optional[str] = None
    dealer_name: Optional[str] = None

    # TCK-018: KI-Disclosure tracking
    disclosure_given: bool = False
    disclosure_given_ts: Optional[datetime] = None


@app.on_event("startup")
async def startup():
    global db_pool, redis_client

    # Initialize PostgreSQL connection pool
    database_url = os.getenv('DATABASE_URL', 'postgresql://autocalyst:autocalyst_dev_password@localhost:5432/autocalyst')
    db_pool = await asyncpg.create_pool(database_url, min_size=5, max_size=20)

    # Initialize Redis client (for conversation state caching)
    redis_url = os.getenv('REDIS_URL', 'redis://localhost:6379')
    redis_client = await aioredis.from_url(redis_url, decode_responses=True)

    print("âœ… Conversation Orchestrator started - Database pool and Redis client initialized")


@app.on_event("shutdown")
async def shutdown():
    global db_pool, redis_client
    if db_pool:
        await db_pool.close()
    if redis_client:
        await redis_client.close()
    print("Conversation Orchestrator shutdown")


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        await redis_client.ping()
        async with db_pool.acquire() as conn:
            await conn.fetchval("SELECT 1")
        return {"status": "healthy", "service": "orchestrator", "version": "0.1.0"}
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Health check failed: {str(e)}")


@app.post("/api/v1/calls/start", response_model=StartCallResponse, status_code=201)
async def start_call(request: StartCallRequest):
    """
    Start a new outbound call

    Flow:
    1. DNC check (100% coverage, CR-002)
    2. Business-hours check (Mo-Fr 08:00-18:00, NFR-003)
    3. Update lead state to DIALING
    4. Emit T_CallStart event
    5. Initiate Twilio call
    6. Return call_id for tracking

    NOTE: Actual Twilio integration requires valid credentials
    This skeleton emits events and manages state machine
    """
    call_id = uuid4()

    # 1. DNC check (CR-002: 100% pre-call coverage)
    async with httpx.AsyncClient() as client:
        dnc_response = await client.get(
            f"{DNC_MANAGER_URL}/api/v1/dnc/check/{request.tenant_id}/{request.phone_number}"
        )
        if dnc_response.status_code == 200:
            dnc_data = dnc_response.json()
            if dnc_data.get('is_dnc', False):
                # Phone number is opted out - do NOT call
                print(f"â›” DNC block: {request.phone_number} (tenant: {request.tenant_id})")

                # Update lead state to DNC
                async with db_pool.acquire() as conn:
                    await conn.execute(f"SET app.current_tenant_id = '{request.tenant_id}'")
                    await conn.execute("""
                        UPDATE leads SET state = 'DNC', updated_at = NOW()
                        WHERE lead_id = $1
                    """, request.lead_id)

                raise HTTPException(
                    status_code=403,
                    detail=f"Phone number {request.phone_number} is on DNC list (opted out: {dnc_data.get('opted_out_at')})"
                )

    # 2. Business-hours check (Mo-Fr 08:00-18:00 CET/CEST)
    # NOTE: Full implementation requires PLZâ†’Bundeslandâ†’Holiday mapping
    # For M1 skeleton, we use a simplified check
    now_cet = datetime.utcnow() + timedelta(hours=1)  # Simplified: UTC+1 (CET)
    if now_cet.weekday() >= 5:  # Saturday=5, Sunday=6
        raise HTTPException(
            status_code=400,
            detail=f"Outside business hours: No calls on weekends (current: {now_cet.strftime('%A')})"
        )
    if not (8 <= now_cet.hour < 18):
        raise HTTPException(
            status_code=400,
            detail=f"Outside business hours: Calls only Mo-Fr 08:00-18:00 CET (current: {now_cet.hour:02d}:00)"
        )

    # 3. Update lead state to DIALING
    async with db_pool.acquire() as conn:
        await conn.execute(f"SET app.current_tenant_id = '{request.tenant_id}'")
        await conn.execute("""
            UPDATE leads
            SET state = 'DIALING', attempts_count = $1, updated_at = NOW()
            WHERE lead_id = $2
        """, request.attempt_number, request.lead_id)

    # 4. Emit T_CallStart event
    T_CallStart = datetime.utcnow()
    async with httpx.AsyncClient() as client:
        event_payload = {
            "tenant_id": str(request.tenant_id),
            "lead_id": str(request.lead_id),
            "campaign_id": str(request.campaign_id),
            "phone_number": request.phone_number,
            "attempt_number": request.attempt_number,
            "T_CallStart": T_CallStart.isoformat(),
            "handover_status": "NONE"
        }
        await client.post(
            f"{EVENT_STORE_URL}/api/v1/events/emit",
            json=event_payload,
            headers={"Idempotency-Key": str(call_id)}
        )

    # 5. Initialize conversation context in Redis
    context = ConversationContext(
        call_id=call_id,
        tenant_id=request.tenant_id,
        lead_id=request.lead_id,
        campaign_id=request.campaign_id,
        phone_number=request.phone_number,
        attempt_number=request.attempt_number,
        state=CallState.DIALING,
        phase=ConversationPhase.GREETING,
        T_CallStart=T_CallStart,
        lead_first_name=request.lead_context.get('first_name') if request.lead_context else None,
        lead_company=request.lead_context.get('company') if request.lead_context else None,
        dealer_name=request.lead_context.get('dealer_name') if request.lead_context else None
    )

    cache_key = f"call:{call_id}"
    await redis_client.setex(
        cache_key,
        3600,  # 1 hour TTL
        context.json()
    )

    # 6. TODO: Initiate Twilio call (requires valid credentials)
    # For M1 skeleton, we log the intent
    print(f"ðŸ“ž Starting call: {call_id} â†’ {request.phone_number} (tenant: {request.tenant_id}, attempt: {request.attempt_number})")

    return StartCallResponse(
        call_id=call_id,
        state=CallState.DIALING,
        message=f"Call initiated to {request.phone_number} (attempt {request.attempt_number}/3)"
    )


@app.post("/api/v1/calls/{call_id}/connect")
async def handle_call_connected(call_id: UUID):
    """
    Webhook handler for Twilio call connected event

    Updates state to CONNECTED and emits T_FirstConnected event
    """
    cache_key = f"call:{call_id}"
    context_json = await redis_client.get(cache_key)

    if not context_json:
        raise HTTPException(status_code=404, detail=f"Call {call_id} not found")

    context = ConversationContext.parse_raw(context_json)

    # Update state
    context.state = CallState.CONNECTED
    context.T_FirstConnected = datetime.utcnow()

    # Update Redis
    await redis_client.setex(cache_key, 3600, context.json())

    # Update lead state
    async with db_pool.acquire() as conn:
        await conn.execute(f"SET app.current_tenant_id = '{context.tenant_id}'")
        await conn.execute("""
            UPDATE leads SET state = 'CONNECTED', updated_at = NOW()
            WHERE lead_id = $1
        """, context.lead_id)

    # Emit T_FirstConnected event
    async with httpx.AsyncClient() as client:
        event_payload = {
            "tenant_id": str(context.tenant_id),
            "lead_id": str(context.lead_id),
            "campaign_id": str(context.campaign_id),
            "phone_number": context.phone_number,
            "attempt_number": context.attempt_number,
            "T_CallStart": context.T_CallStart.isoformat(),
            "T_FirstConnected": context.T_FirstConnected.isoformat(),
            "handover_status": "NONE"
        }
        await client.post(
            f"{EVENT_STORE_URL}/api/v1/events/emit",
            json=event_payload
        )

    print(f"âœ… Call connected: {call_id} (lead: {context.lead_id})")

    return {"status": "connected", "call_id": str(call_id), "phase": context.phase}


@app.get("/api/v1/calls/{call_id}/context")
async def get_call_context(call_id: UUID):
    """
    Retrieve current conversation context for a call
    Used by STT/TTS and LLM pipeline
    """
    cache_key = f"call:{call_id}"
    context_json = await redis_client.get(cache_key)

    if not context_json:
        raise HTTPException(status_code=404, detail=f"Call {call_id} not found")

    context = ConversationContext.parse_raw(context_json)
    return context.dict()


@app.post("/api/v1/calls/{call_id}/transcript")
async def append_transcript(call_id: UUID, role: str, content: str):
    """
    Append utterance to conversation transcript

    Used by STT/TTS pipeline to maintain conversation history
    """
    cache_key = f"call:{call_id}"
    context_json = await redis_client.get(cache_key)

    if not context_json:
        raise HTTPException(status_code=404, detail=f"Call {call_id} not found")

    context = ConversationContext.parse_raw(context_json)

    # Append to transcript
    context.transcript.append({"role": role, "content": content})

    # Simple opt-out detection (keyword matching)
    # TODO: Replace with LLM-based intent detection
    opt_out_keywords = ['opt out', 'remove me', 'unsubscribe', 'stop calling', 'take me off']
    if any(keyword in content.lower() for keyword in opt_out_keywords):
        context.opt_out_detected = True
        print(f"âš ï¸  Opt-out detected in call {call_id}: '{content}'")

    # Update Redis
    await redis_client.setex(cache_key, 3600, context.json())

    return {"status": "appended", "transcript_length": len(context.transcript)}


@app.post("/api/v1/calls/{call_id}/disclosure")
async def mark_disclosure_given(call_id: UUID):
    """
    TCK-018: Mark KI-Disclosure as given for this call

    Must be called during DISCLOSURE phase before transitioning to BOOKING/HANDOVER.
    Orchestrator must enforce 100% disclosure coverage.

    Returns:
        - disclosure_given: True
        - disclosure_given_ts: Timestamp when disclosure was given
    """
    cache_key = f"call:{call_id}"
    context_json = await redis_client.get(cache_key)

    if not context_json:
        raise HTTPException(status_code=404, detail=f"Call {call_id} not found")

    context = ConversationContext.parse_raw(context_json)

    # Mark disclosure as given
    context.disclosure_given = True
    context.disclosure_given_ts = datetime.utcnow()
    context.phase = ConversationPhase.QUALIFICATION  # Auto-advance to next phase

    # Update Redis
    await redis_client.setex(cache_key, 3600, context.json())

    # Update lead record
    async with db_pool.acquire() as conn:
        await conn.execute(f"SET app.current_tenant_id = '{context.tenant_id}'")
        await conn.execute("""
            UPDATE leads
            SET disclosure_given_ts = $1, updated_at = NOW()
            WHERE lead_id = $2
        """, context.disclosure_given_ts, context.lead_id)

    print(f"✅ KI-Disclosure marked for call {call_id} (lead: {context.lead_id})")

    return {
        "status": "disclosure_given",
        "call_id": str(call_id),
        "disclosure_given_ts": context.disclosure_given_ts.isoformat(),
        "next_phase": context.phase
    }


@app.post("/api/v1/calls/{call_id}/booking")
async def handle_booking_intent(call_id: UUID, appointment_slot: datetime):
    """
    TCK-018: Handle booking intent - REQUIRES disclosure_given = True

    Enforcement:
    - If disclosure_given = False → HTTP 400 error
    - If disclosure_given = True → Proceed with booking

    Args:
        call_id: Call ID
        appointment_slot: Requested appointment datetime

    Returns:
        - appointment_id: UUID
        - appointment_slot: datetime
    """
    cache_key = f"call:{call_id}"
    context_json = await redis_client.get(cache_key)

    if not context_json:
        raise HTTPException(status_code=404, detail=f"Call {call_id} not found")

    context = ConversationContext.parse_raw(context_json)

    # TCK-018: Enforce disclosure before booking
    if not context.disclosure_given:
        raise HTTPException(
            status_code=400,
            detail="KI-Disclosure not given. Cannot proceed with booking. (TCK-018 enforcement)"
        )

    # Generate appointment ID
    appointment_id = uuid4()

    # Update context
    context.booking_intent_detected = True
    context.T_Booking = datetime.utcnow()
    context.phase = ConversationPhase.CONFIRMATION

    # Update Redis
    await redis_client.setex(cache_key, 3600, context.json())

    # Update lead record
    async with db_pool.acquire() as conn:
        await conn.execute(f"SET app.current_tenant_id = '{context.tenant_id}'")
        await conn.execute("""
            UPDATE leads
            SET updated_at = NOW()
            WHERE lead_id = $1
        """, context.lead_id)

    # Emit booking event
    async with httpx.AsyncClient() as client:
        event_payload = {
            "tenant_id": str(context.tenant_id),
            "lead_id": str(context.lead_id),
            "campaign_id": str(context.campaign_id),
            "phone_number": context.phone_number,
            "appointment_id": str(appointment_id),
            "appointment_slot": appointment_slot.isoformat(),
            "T_Booking": context.T_Booking.isoformat(),
            "disclosure_flag": True  # TCK-018: Always true if we reach here
        }
        await client.post(
            f"{EVENT_STORE_URL}/api/v1/events/emit",
            json=event_payload
        )

    print(f"📅 Booking created: {appointment_id} for call {call_id} at {appointment_slot.isoformat()}")

    return {
        "status": "booking_created",
        "appointment_id": str(appointment_id),
        "appointment_slot": appointment_slot.isoformat(),
        "call_id": str(call_id)
    }


@app.post("/api/v1/calls/{call_id}/handover")
async def request_handover(call_id: UUID, dealer_id: UUID, context_summary: str):
    """
    TCK-018: Request warm handover - REQUIRES disclosure_given = True

    Enforcement:
    - If disclosure_given = False → HTTP 400 error
    - If disclosure_given = True → Proceed with handover request

    Args:
        call_id: Call ID
        dealer_id: Target dealer/SDR/BDR UUID
        context_summary: Summary of conversation for handover

    Returns:
        - handover_id: UUID
        - handover_status: 'REQUESTED'
    """
    cache_key = f"call:{call_id}"
    context_json = await redis_client.get(cache_key)

    if not context_json:
        raise HTTPException(status_code=404, detail=f"Call {call_id} not found")

    context = ConversationContext.parse_raw(context_json)

    # TCK-018: Enforce disclosure before handover
    if not context.disclosure_given:
        raise HTTPException(
            status_code=400,
            detail="KI-Disclosure not given. Cannot proceed with handover. (TCK-018 enforcement)"
        )

    # Create handover record
    handover_id = uuid4()
    T_HandoverRequest = datetime.utcnow()

    async with db_pool.acquire() as conn:
        await conn.execute(f"SET app.current_tenant_id = '{context.tenant_id}'")
        await conn.execute("""
            INSERT INTO handovers (
                handover_id, tenant_id, lead_id, dealer_id,
                handover_status, T_HandoverRequest, context, created_at, updated_at
            ) VALUES ($1, $2, $3, $4, 'REQUESTED', $5, $6, $5, $5)
        """, handover_id, context.tenant_id, context.lead_id, dealer_id, T_HandoverRequest, context_summary)

    # Update context
    context.handover_requested = True
    context.phase = ConversationPhase.HANDOVER

    # Update Redis
    await redis_client.setex(cache_key, 3600, context.json())

    # Emit handover event
    async with httpx.AsyncClient() as client:
        event_payload = {
            "tenant_id": str(context.tenant_id),
            "lead_id": str(context.lead_id),
            "campaign_id": str(context.campaign_id),
            "phone_number": context.phone_number,
            "handover_status": "REQUESTED",
            "handover_ts": T_HandoverRequest.isoformat(),
            "dealer_id": str(dealer_id),
            "disclosure_flag": True  # TCK-018: Always true if we reach here
        }
        await client.post(
            f"{EVENT_STORE_URL}/api/v1/events/emit",
            json=event_payload
        )

    print(f"🤝 Handover requested: {handover_id} for call {call_id} to dealer {dealer_id}")

    return {
        "status": "handover_requested",
        "handover_id": str(handover_id),
        "handover_status": "REQUESTED",
        "call_id": str(call_id),
        "dealer_id": str(dealer_id)
    }


@app.post("/api/v1/calls/{call_id}/complete")
async def complete_call(
    call_id: UUID,
    outcome: str,
    call_duration_sec: int,
    appointment_id: Optional[UUID] = None,
    appointment_slot: Optional[datetime] = None
):
    """
    Complete a call and emit final outcome event

    Outcome must be one of Event Schema v1 tokens:
    - CONNECTED_QUALIFIED_BOOKED
    - CONNECTED_DISQUALIFIED
    - CONNECTED_QUALIFIED_CALLBACK
    - VOICEMAIL
    - NO_ANSWER
    - OPT_OUT
    - CALL_BACK_LATER
    - TECHNICAL_FAILURE
    """
    VALID_OUTCOMES = [
        'CONNECTED_QUALIFIED_BOOKED',
        'CONNECTED_DISQUALIFIED',
        'CONNECTED_QUALIFIED_CALLBACK',
        'VOICEMAIL',
        'NO_ANSWER',
        'OPT_OUT',
        'CALL_BACK_LATER',
        'TECHNICAL_FAILURE'
    ]

    if outcome not in VALID_OUTCOMES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid outcome. Must be one of: {VALID_OUTCOMES}"
        )

    cache_key = f"call:{call_id}"
    context_json = await redis_client.get(cache_key)

    if not context_json:
        raise HTTPException(status_code=404, detail=f"Call {call_id} not found")

    context = ConversationContext.parse_raw(context_json)

    # Update state
    context.state = CallState.COMPLETED

    # Generate transcript summary (simplified for M1)
    transcript_summary = f"Call with {context.phone_number}. {len(context.transcript)} utterances. Outcome: {outcome}."

    # Update lead state
    async with db_pool.acquire() as conn:
        await conn.execute(f"SET app.current_tenant_id = '{context.tenant_id}'")
        await conn.execute("""
            UPDATE leads
            SET state = 'COMPLETED', final_outcome = $1, updated_at = NOW()
            WHERE lead_id = $2
        """, outcome, context.lead_id)

        # If opt-out detected, add to DNC list
        if outcome == 'OPT_OUT' or context.opt_out_detected:
            async with httpx.AsyncClient() as client:
                await client.post(
                    f"{DNC_MANAGER_URL}/api/v1/dnc/add",
                    json={
                        "tenant_id": str(context.tenant_id),
                        "phone_number": context.phone_number,
                        "source": "CALL",
                        "reason": "Opt-out during call"
                    }
                )

    # Emit final outcome event
    async with httpx.AsyncClient() as client:
        event_payload = {
            "tenant_id": str(context.tenant_id),
            "lead_id": str(context.lead_id),
            "campaign_id": str(context.campaign_id),
            "phone_number": context.phone_number,
            "attempt_number": context.attempt_number,
            "outcome": outcome,
            "appointment_id": str(appointment_id) if appointment_id else None,
            "appointment_slot": appointment_slot.isoformat() if appointment_slot else None,
            "call_duration_sec": call_duration_sec,
            "transcript_summary": transcript_summary,
            "opt_out_detected": context.opt_out_detected,
            "T_CallStart": context.T_CallStart.isoformat() if context.T_CallStart else None,
            "T_FirstConnected": context.T_FirstConnected.isoformat() if context.T_FirstConnected else None,
            "T_Booking": context.T_Booking.isoformat() if context.T_Booking else None,
            "handover_status": "REQUESTED" if context.handover_requested else "NONE"
        }
        await client.post(
            f"{EVENT_STORE_URL}/api/v1/events/emit",
            json=event_payload
        )

    # Clean up Redis (keep for 10 min for debugging)
    await redis_client.expire(cache_key, 600)

    print(f"âœ… Call completed: {call_id} â†’ {outcome} (duration: {call_duration_sec}s)")

    return {
        "status": "completed",
        "call_id": str(call_id),
        "outcome": outcome,
        "opt_out_detected": context.opt_out_detected
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

