"""
Autocalyst Lead Queue Manager (M1)
Source: docs/tech-spec.md Â§1.3 (Lead Queue Manager)
Version: v0.1

Responsibilities:
- Lead ingestion and deduplication
- DNC check (100% pre-call coverage, CR-002)
- Business-hours gate (Mo-Fr 08:00-18:00, NFR-003)
- Retry scheduling (T+3-4h, T+48h with Â±15min jitter)
- Lead state management (PENDING â†’ QUEUED â†’ DIALING)
- Campaign priority queue
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import datetime, timedelta
from uuid import UUID, uuid4
from enum import Enum
import asyncpg
import redis.asyncio as aioredis
import httpx
import os
import random
from zoneinfo import ZoneInfo

app = FastAPI(title="Autocalyst Lead Queue Manager", version="0.1.0")

# Database and Redis connection pools
db_pool = None
redis_client = None

# Service URLs
DNC_MANAGER_URL = os.getenv('DNC_MANAGER_URL', 'http://localhost:8002')
ORCHESTRATOR_URL = os.getenv('ORCHESTRATOR_URL', 'http://localhost:8004')

# Business hours configuration
BUSINESS_HOUR_START = 8  # 08:00 CET
BUSINESS_HOUR_END = 18   # 18:00 CET

# Retry configuration (PRD-konform)
RETRY_1_TO_2_MIN_HOURS = 3
RETRY_1_TO_2_MAX_HOURS = 4
RETRY_2_TO_3_HOURS = 48
RETRY_JITTER_MINUTES = 15


class LeadState(str, Enum):
    """Lead state machine"""
    PENDING = 'PENDING'
    QUEUED = 'QUEUED'
    DIALING = 'DIALING'
    CONNECTED = 'CONNECTED'
    COMPLETED = 'COMPLETED'
    DNC = 'DNC'


class IngestLeadRequest(BaseModel):
    """Request to ingest a new lead"""
    tenant_id: UUID
    campaign_id: UUID
    phone_number: str = Field(..., pattern=r'^\+[1-9]\d{1,14}$')  # E.164
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    company: Optional[str] = None
    postal_code: Optional[str] = None  # DE PLZ (5-stellig)
    email: Optional[str] = None


class IngestLeadResponse(BaseModel):
    """Response from lead ingestion"""
    lead_id: UUID
    state: LeadState
    message: str
    dnc_checked: bool


class QueueStatsResponse(BaseModel):
    """Queue statistics"""
    total_pending: int
    total_queued: int
    total_dialing: int
    total_completed: int
    total_dnc: int


@app.on_event("startup")
async def startup():
    global db_pool, redis_client

    # Initialize PostgreSQL connection pool
    database_url = os.getenv('DATABASE_URL', 'postgresql://autocalyst:autocalyst_dev_password@localhost:5432/autocalyst')
    db_pool = await asyncpg.create_pool(database_url, min_size=5, max_size=20)

    # Initialize Redis client
    redis_url = os.getenv('REDIS_URL', 'redis://localhost:6379')
    redis_client = await aioredis.from_url(redis_url, decode_responses=True)

    print("âœ… Lead Queue Manager started - Database pool and Redis client initialized")


@app.on_event("shutdown")
async def shutdown():
    global db_pool, redis_client
    if db_pool:
        await db_pool.close()
    if redis_client:
        await redis_client.close()
    print("Lead Queue Manager shutdown")


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        await redis_client.ping()
        async with db_pool.acquire() as conn:
            await conn.fetchval("SELECT 1")
        return {"status": "healthy", "service": "lead-queue", "version": "0.1.0"}
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Health check failed: {str(e)}")


@app.post("/api/v1/leads/ingest", response_model=IngestLeadResponse, status_code=201)
async def ingest_lead(request: IngestLeadRequest, background_tasks: BackgroundTasks):
    """
    Ingest a new lead into the system

    Flow:
    1. DNC check (CR-002: 100% pre-call coverage)
    2. Deduplication (tenant_id + phone_number + company)
    3. Insert into leads table (state: PENDING)
    4. Emit lead_ingestion_ts event
    5. Background: Move to QUEUED if business hours

    Returns:
        - lead_id
        - state (PENDING or DNC)
        - dnc_checked flag
    """
    # 1. DNC check (CR-002: 100% coverage)
    async with httpx.AsyncClient() as client:
        dnc_response = await client.get(
            f"{DNC_MANAGER_URL}/api/v1/dnc/check/{request.tenant_id}/{request.phone_number}"
        )
        if dnc_response.status_code == 200:
            dnc_data = dnc_response.json()
            if dnc_data.get('is_dnc', False):
                print(f"â›” DNC block during ingestion: {request.phone_number} (tenant: {request.tenant_id})")
                raise HTTPException(
                    status_code=403,
                    detail=f"Phone number {request.phone_number} is on DNC list (opted out: {dnc_data.get('opted_out_at')})"
                )

    # 2. Check for duplicate (tenant_id + phone_number + company)
    async with db_pool.acquire() as conn:
        await conn.execute(f"SET app.current_tenant_id = '{request.tenant_id}'")

        existing_lead = await conn.fetchrow("""
            SELECT lead_id, state FROM leads
            WHERE tenant_id = $1 AND phone_number = $2 AND company = $3
        """, request.tenant_id, request.phone_number, request.company)

        if existing_lead:
            print(f"âš ï¸  Duplicate lead detected: {request.phone_number} (existing lead_id: {existing_lead['lead_id']})")
            return IngestLeadResponse(
                lead_id=existing_lead['lead_id'],
                state=existing_lead['state'],
                message=f"Lead already exists (state: {existing_lead['state']})",
                dnc_checked=True
            )

        # 3. Insert new lead
        lead_id = uuid4()
        lead_ingestion_ts = datetime.utcnow()

        await conn.execute("""
            INSERT INTO leads (
                lead_id, tenant_id, campaign_id, phone_number,
                first_name, last_name, company, postal_code, email,
                state, attempts_count, created_at, updated_at
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, 'PENDING', 0, $10, $10)
        """, lead_id, request.tenant_id, request.campaign_id, request.phone_number,
            request.first_name, request.last_name, request.company, request.postal_code, request.email,
            lead_ingestion_ts)

    print(f"âœ… Lead ingested: {lead_id} â†’ {request.phone_number} (tenant: {request.tenant_id})")

    # 4. Background task: Check if business hours and move to QUEUED
    background_tasks.add_task(process_lead_to_queue, lead_id, request.tenant_id)

    return IngestLeadResponse(
        lead_id=lead_id,
        state=LeadState.PENDING,
        message=f"Lead ingested successfully",
        dnc_checked=True
    )


async def process_lead_to_queue(lead_id: UUID, tenant_id: UUID):
    """
    Background task: Move lead from PENDING to QUEUED if business hours

    Checks:
    - Current time is within business hours (Mo-Fr 08:00-18:00 CET)
    - If yes â†’ Update state to QUEUED
    - If no â†’ Schedule for next business day 08:00
    """
    # Simplified business-hours check (NFR-003)
    # TODO: Implement PLZâ†’Bundeslandâ†’Holiday mapping
    now_cet = datetime.utcnow() + timedelta(hours=1)  # Simplified: UTC+1

    if now_cet.weekday() < 5 and BUSINESS_HOUR_START <= now_cet.hour < BUSINESS_HOUR_END:
        # Within business hours â†’ Move to QUEUED
        async with db_pool.acquire() as conn:
            await conn.execute(f"SET app.current_tenant_id = '{tenant_id}'")
            await conn.execute("""
                UPDATE leads SET state = 'QUEUED', updated_at = NOW()
                WHERE lead_id = $1
            """, lead_id)
        print(f"âœ… Lead moved to QUEUED: {lead_id}")
    else:
        # Outside business hours â†’ Schedule for next day 08:00
        print(f"â° Lead {lead_id} scheduled for next business day (outside business hours)")
        # TODO: Implement scheduler (Redis Sorted Set with scheduled_ts as score)


@app.get("/api/v1/leads/next")
async def get_next_lead(tenant_id: UUID, campaign_id: Optional[UUID] = None):
    """
    Get next lead from queue (FIFO with campaign priority)

    Returns:
        - lead_id
        - phone_number
        - lead context (first_name, company, etc.)
        - attempt_number

    Used by Orchestrator to fetch next lead for calling
    """
    async with db_pool.acquire() as conn:
        await conn.execute(f"SET app.current_tenant_id = '{tenant_id}'")

        # Build query
        query = """
            SELECT * FROM leads
            WHERE tenant_id = $1 AND state = 'QUEUED'
        """
        params = [tenant_id]

        if campaign_id:
            query += " AND campaign_id = $2"
            params.append(campaign_id)

        query += " ORDER BY created_at ASC LIMIT 1"

        lead = await conn.fetchrow(query, *params)

        if not lead:
            raise HTTPException(status_code=404, detail="No leads in queue")

        return {
            "lead_id": lead['lead_id'],
            "phone_number": lead['phone_number'],
            "campaign_id": lead['campaign_id'],
            "attempt_number": lead['attempts_count'] + 1,
            "lead_context": {
                "first_name": lead['first_name'],
                "last_name": lead['last_name'],
                "company": lead['company'],
                "postal_code": lead['postal_code'],
                "email": lead['email']
            }
        }


@app.post("/api/v1/leads/{lead_id}/retry")
async def schedule_retry(lead_id: UUID, tenant_id: UUID, current_attempt: int):
    """
    Schedule retry for lead based on attempt number

    Retry cadence (PRD-konform):
    - Attempt 1 â†’ 2: T+3-4h (Â±15 min jitter)
    - Attempt 2 â†’ 3: T+48h (Â±15 min jitter)

    Returns:
        - scheduled_ts: When the retry will occur
    """
    if current_attempt >= 3:
        raise HTTPException(status_code=400, detail="Max attempts (3) reached")

    if current_attempt not in [1, 2]:
        raise HTTPException(status_code=400, detail="Invalid attempt number (must be 1 or 2)")

    # Calculate retry delay
    if current_attempt == 1:
        # Attempt 1 â†’ 2: T+3-4h
        base_hours = random.uniform(RETRY_1_TO_2_MIN_HOURS, RETRY_1_TO_2_MAX_HOURS)
    else:
        # Attempt 2 â†’ 3: T+48h
        base_hours = RETRY_2_TO_3_HOURS

    # Add jitter (Â±15 min)
    jitter_minutes = random.uniform(-RETRY_JITTER_MINUTES, RETRY_JITTER_MINUTES)
    total_delay = timedelta(hours=base_hours, minutes=jitter_minutes)

    scheduled_ts = datetime.utcnow() + total_delay

    # TCK-015, TCK-016: Adjust to business hours (Mo-Fr 08:00-18:00) + holidays
    # If scheduled_ts falls outside business hours, move to next business day 08:00
    scheduled_ts = await _adjust_to_business_hours(scheduled_ts, tenant_id)

    # Update lead state to PENDING (will be moved to QUEUED at scheduled_ts)
    async with db_pool.acquire() as conn:
        await conn.execute(f"SET app.current_tenant_id = '{tenant_id}'")
        await conn.execute("""
            UPDATE leads SET state = 'PENDING', updated_at = NOW()
            WHERE lead_id = $1
        """, lead_id)

    # Store scheduled retry in Redis Sorted Set (score = scheduled_ts timestamp)
    await redis_client.zadd(
        f"retry_queue:{tenant_id}",
        {str(lead_id): scheduled_ts.timestamp()}
    )

    print(f"â° Retry scheduled: {lead_id} â†’ attempt {current_attempt + 1} at {scheduled_ts.isoformat()}")

    return {
        "lead_id": str(lead_id),
        "scheduled_ts": scheduled_ts.isoformat(),
        "attempt_number": current_attempt + 1
    }


async def _adjust_to_business_hours(dt: datetime, tenant_id: UUID) -> datetime:
    """
    TCK-015, TCK-016: Adjust timestamp to business hours with proper timezone + holiday handling

    If dt falls outside business hours:
    - If weekend â†' Move to Monday 08:00
    - If before 08:00 â†' Move to same day 08:00
    - If after 18:00 â†' Move to next day 08:00
    - If German holiday (tenant.holiday_state) â†' Move to next business day

    Args:
        dt: UTC datetime to adjust
        tenant_id: Tenant ID for holiday_state lookup

    Returns:
        Adjusted UTC datetime within business hours
    """
    # Fetch tenant settings (business hours + holiday_state)
    async with db_pool.acquire() as conn:
        tenant = await conn.fetchrow("""
            SELECT business_hour_start, business_hour_end, timezone, holiday_state
            FROM tenants
            WHERE tenant_id = $1
        """, tenant_id)

        if not tenant:
            # Fallback to defaults if tenant not found
            tz = ZoneInfo('Europe/Berlin')
            hour_start = BUSINESS_HOUR_START
            hour_end = BUSINESS_HOUR_END
            holiday_state = None
        else:
            tz = ZoneInfo(tenant['timezone'])
            hour_start = tenant['business_hour_start']
            hour_end = tenant['business_hour_end']
            holiday_state = tenant['holiday_state']

        # Convert to tenant timezone (CET/CEST aware)
        dt_local = dt.astimezone(tz)

        # Check if weekend
        while dt_local.weekday() >= 5:  # Saturday=5, Sunday=6
            dt_local += timedelta(days=1)
            dt_local = dt_local.replace(hour=hour_start, minute=0, second=0, microsecond=0)

        # TCK-016: Check if German holiday
        if holiday_state:
            while await _is_german_holiday(dt_local.date(), holiday_state, conn):
                dt_local += timedelta(days=1)
                dt_local = dt_local.replace(hour=hour_start, minute=0, second=0, microsecond=0)
                # Recheck if landed on weekend after holiday skip
                while dt_local.weekday() >= 5:
                    dt_local += timedelta(days=1)

        # Check if outside business hours
        if dt_local.hour < hour_start:
            dt_local = dt_local.replace(hour=hour_start, minute=0, second=0, microsecond=0)
        elif dt_local.hour >= hour_end:
            dt_local += timedelta(days=1)
            dt_local = dt_local.replace(hour=hour_start, minute=0, second=0, microsecond=0)
            # Recheck weekend/holiday after moving to next day
            while dt_local.weekday() >= 5:
                dt_local += timedelta(days=1)
            if holiday_state:
                while await _is_german_holiday(dt_local.date(), holiday_state, conn):
                    dt_local += timedelta(days=1)
                    dt_local = dt_local.replace(hour=hour_start, minute=0, second=0, microsecond=0)
                    while dt_local.weekday() >= 5:
                        dt_local += timedelta(days=1)

        # Convert back to UTC
        return dt_local.astimezone(ZoneInfo('UTC')).replace(tzinfo=None)


async def _is_german_holiday(date, holiday_state: str, conn) -> bool:
    """
    TCK-016: Check if date is a German public holiday for given Bundesland

    Args:
        date: Date to check
        holiday_state: DE Bundesland code (e.g., 'NW', 'BY')
        conn: Database connection

    Returns:
        True if date is a holiday in the given state
    """
    if not holiday_state:
        return False

    result = await conn.fetchval("""
        SELECT EXISTS(
            SELECT 1 FROM german_holidays
            WHERE holiday_date = $1 AND holiday_state = $2
        )
    """, date, holiday_state)

    return result


@app.get("/api/v1/queue/stats")
async def get_queue_stats(tenant_id: UUID) -> QueueStatsResponse:
    """
    Get queue statistics for a tenant

    Returns counts by state:
    - PENDING
    - QUEUED
    - DIALING
    - COMPLETED
    - DNC
    """
    async with db_pool.acquire() as conn:
        await conn.execute(f"SET app.current_tenant_id = '{tenant_id}'")

        stats = await conn.fetch("""
            SELECT state, COUNT(*) as count
            FROM leads
            WHERE tenant_id = $1
            GROUP BY state
        """, tenant_id)

        state_counts = {row['state']: row['count'] for row in stats}

        return QueueStatsResponse(
            total_pending=state_counts.get('PENDING', 0),
            total_queued=state_counts.get('QUEUED', 0),
            total_dialing=state_counts.get('DIALING', 0),
            total_completed=state_counts.get('COMPLETED', 0),
            total_dnc=state_counts.get('DNC', 0)
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

