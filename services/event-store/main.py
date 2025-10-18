"""
Autocalyst Event Store API (M0 Foundation)
Source: docs/tech-spec.md §1.9 (Event Store)
Version: v0.1
"""

from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import datetime
from uuid import UUID, uuid4
import asyncpg
import os

app = FastAPI(title="Autocalyst Event Store API", version="0.1.0")

# Database connection pool
db_pool = None

# Event Schema v1 (EXACT outcome tokens, NO wildcards)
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

VALID_HANDOVER_STATUS = ['NONE', 'REQUESTED', 'HANDOVER_ACCEPTED', 'FAILED']


class EmitEventRequest(BaseModel):
    """Event Schema v1 - strict adherence to PRD Appendix A"""
    tenant_id: UUID
    lead_id: UUID
    campaign_id: Optional[UUID] = None
    phone_number: Optional[str] = None
    attempt_number: Optional[int] = Field(None, ge=1, le=3)
    outcome: Optional[str] = None
    appointment_id: Optional[UUID] = None
    appointment_slot: Optional[datetime] = None
    call_duration_sec: Optional[int] = None
    transcript_summary: Optional[str] = None
    opt_out_detected: bool = False
    dealer_id: Optional[UUID] = None

    # Timestamps (Event Schema v1)
    T_CallStart: Optional[datetime] = None
    T_FirstConnected: Optional[datetime] = None
    T_Booking: Optional[datetime] = None
    T_IcsDelivered: Optional[datetime] = None
    T_EventCreated: Optional[datetime] = None
    T_EventAccepted: Optional[datetime] = None
    disclosure_flag: bool = False
    dnc_check_ts: Optional[datetime] = None
    opt_out_ts: Optional[datetime] = None
    dnc_update_confirmed_ts: Optional[datetime] = None
    lead_ingestion_ts: Optional[datetime] = None
    lead_timezone: str = 'CET'

    # Handover Fields (ADR-006)
    handover_status: str = 'NONE'
    handover_ts: Optional[datetime] = None

    @validator('outcome')
    def validate_outcome(cls, v):
        if v is not None and v not in VALID_OUTCOMES:
            raise ValueError(f'Invalid outcome. Must be one of: {VALID_OUTCOMES}')
        return v

    @validator('handover_status')
    def validate_handover_status(cls, v):
        if v not in VALID_HANDOVER_STATUS:
            raise ValueError(f'Invalid handover_status. Must be one of: {VALID_HANDOVER_STATUS}')
        return v


class EmitEventResponse(BaseModel):
    event_id: UUID
    timestamp: datetime


class QueryEventsRequest(BaseModel):
    tenant_id: UUID
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    outcome: Optional[str] = None
    lead_id: Optional[UUID] = None
    limit: int = Field(100, le=1000)
    offset: int = 0


@app.on_event("startup")
async def startup():
    global db_pool
    database_url = os.getenv('DATABASE_URL', 'postgresql://autocalyst:autocalyst_dev_password@localhost:5432/autocalyst')
    db_pool = await asyncpg.create_pool(database_url, min_size=5, max_size=20)
    print("✅ Event Store API started - Database pool initialized")


@app.on_event("shutdown")
async def shutdown():
    global db_pool
    if db_pool:
        await db_pool.close()
    print("Event Store API shutdown")


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "event-store", "version": "0.1.0"}


@app.post("/api/v1/events/emit", response_model=EmitEventResponse, status_code=201)
async def emit_event(
    event: EmitEventRequest,
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key")
):
    """
    Emit event to Event Store (append-only log)

    - NFR-006: Audit trail retention 13 months
    - NFR-011: Event-Vollständigkeit 100%
    - Tech Spec §1.9: Event Store API
    """
    event_id = uuid4()
    timestamp = datetime.utcnow()

    async with db_pool.acquire() as conn:
        # Set RLS context (NFR-007: Multi-tenant isolation)
        await conn.execute(f"SET app.current_tenant_id = '{event.tenant_id}'")

        # Insert event (append-only)
        await conn.execute("""
            INSERT INTO events (
                event_id, timestamp, tenant_id, lead_id, campaign_id, phone_number,
                attempt_number, outcome, appointment_id, appointment_slot, call_duration_sec,
                transcript_summary, opt_out_detected, dealer_id,
                T_CallStart, T_FirstConnected, T_Booking, T_IcsDelivered, T_EventCreated, T_EventAccepted,
                disclosure_flag, dnc_check_ts, opt_out_ts, dnc_update_confirmed_ts, lead_ingestion_ts, lead_timezone,
                handover_status, handover_ts
            ) VALUES (
                $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21, $22, $23, $24, $25, $26, $27, $28
            )
        """, event_id, timestamp, event.tenant_id, event.lead_id, event.campaign_id, event.phone_number,
            event.attempt_number, event.outcome, event.appointment_id, event.appointment_slot, event.call_duration_sec,
            event.transcript_summary, event.opt_out_detected, event.dealer_id,
            event.T_CallStart, event.T_FirstConnected, event.T_Booking, event.T_IcsDelivered, event.T_EventCreated, event.T_EventAccepted,
            event.disclosure_flag, event.dnc_check_ts, event.opt_out_ts, event.dnc_update_confirmed_ts, event.lead_ingestion_ts, event.lead_timezone,
            event.handover_status, event.handover_ts
        )

    return EmitEventResponse(event_id=event_id, timestamp=timestamp)


@app.get("/api/v1/events/query")
async def query_events(
    tenant_id: UUID,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    outcome: Optional[str] = None,
    lead_id: Optional[UUID] = None,
    limit: int = 100,
    offset: int = 0
):
    """
    Query events from Event Store

    - RLS enforced (tenant_id filter)
    - Supports filtering by date range, outcome, lead_id
    - Pagination (limit/offset)
    """
    query = "SELECT * FROM events WHERE tenant_id = $1"
    params = [tenant_id]
    param_count = 1

    if start_date:
        param_count += 1
        query += f" AND timestamp >= ${param_count}"
        params.append(start_date)

    if end_date:
        param_count += 1
        query += f" AND timestamp <= ${param_count}"
        params.append(end_date)

    if outcome:
        param_count += 1
        query += f" AND outcome = ${param_count}"
        params.append(outcome)

    if lead_id:
        param_count += 1
        query += f" AND lead_id = ${param_count}"
        params.append(lead_id)

    query += f" ORDER BY timestamp DESC LIMIT ${param_count + 1} OFFSET ${param_count + 2}"
    params.extend([limit, offset])

    async with db_pool.acquire() as conn:
        # Set RLS context
        await conn.execute(f"SET app.current_tenant_id = '{tenant_id}'")

        rows = await conn.fetch(query, *params)
        events = [dict(row) for row in rows]

    return {"events": events, "total": len(events), "limit": limit, "offset": offset}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
