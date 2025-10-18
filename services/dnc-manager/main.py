"""
Autocalyst DNC List Manager API (M0 Foundation)
Source: docs/tech-spec.md Â§1.4 (DNC List Manager)
Version: v0.1

Compliance:
- CR-002: DNC check 100% coverage (pre-call)
- NFR-004: Opt-out propagation P95 <5 min
- NFR-007: Multi-tenant isolation (RLS)
"""

from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel, Field, validator
from typing import Optional
from datetime import datetime
from uuid import UUID
import asyncpg
import redis.asyncio as aioredis
import os
import json

app = FastAPI(title="Autocalyst DNC List Manager API", version="0.1.0")

# Database and Redis connection pools
db_pool = None
redis_client = None

# Cache configuration
DNC_CACHE_TTL = 300  # 5 minutes (NFR-004: <5 min propagation)

VALID_DNC_SOURCES = ['CALL', 'MANUAL', 'IMPORT']


class AddDncRequest(BaseModel):
    """Request model for adding phone number to DNC list"""
    tenant_id: UUID
    phone_number: str = Field(..., pattern=r'^\+[1-9]\d{1,14}$')  # E.164 format
    source: str = 'CALL'
    reason: Optional[str] = None

    @validator('source')
    def validate_source(cls, v):
        if v not in VALID_DNC_SOURCES:
            raise ValueError(f'Invalid source. Must be one of: {VALID_DNC_SOURCES}')
        return v


class AddDncResponse(BaseModel):
    dnc_id: UUID
    phone_number: str
    opted_out_at: datetime
    cache_invalidated: bool


class CheckDncResponse(BaseModel):
    phone_number: str
    is_dnc: bool
    opted_out_at: Optional[datetime] = None
    source: Optional[str] = None
    cache_hit: bool


@app.on_event("startup")
async def startup():
    global db_pool, redis_client

    # Initialize PostgreSQL connection pool
    database_url = os.getenv('DATABASE_URL', 'postgresql://autocalyst:autocalyst_dev_password@localhost:5432/autocalyst')
    db_pool = await asyncpg.create_pool(database_url, min_size=5, max_size=20)

    # Initialize Redis client
    redis_url = os.getenv('REDIS_URL', 'redis://localhost:6379')
    redis_client = await aioredis.from_url(redis_url, decode_responses=True)

    print("âœ… DNC List Manager API started - Database pool and Redis client initialized")


@app.on_event("shutdown")
async def shutdown():
    global db_pool, redis_client
    if db_pool:
        await db_pool.close()
    if redis_client:
        await redis_client.close()
    print("DNC List Manager API shutdown")


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    # Verify Redis and PostgreSQL connectivity
    try:
        await redis_client.ping()
        async with db_pool.acquire() as conn:
            await conn.fetchval("SELECT 1")
        return {"status": "healthy", "service": "dnc-manager", "version": "0.1.0"}
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Health check failed: {str(e)}")


@app.post("/api/v1/dnc/add", response_model=AddDncResponse, status_code=201)
async def add_dnc(request: AddDncRequest):
    """
    Add phone number to DNC list (Do-Not-Call)

    - CR-002: DNC check 100% coverage
    - NFR-004: Cache invalidation <5 min P95
    - NFR-007: Multi-tenant isolation (RLS)

    Cache Strategy:
    1. Insert into PostgreSQL (dnc_list table)
    2. Invalidate Redis cache key immediately
    3. Broadcast to all Lead Queue Manager instances (future: Redis Pub/Sub)
    """
    async with db_pool.acquire() as conn:
        # Set RLS context (NFR-007: Multi-tenant isolation)
        await conn.execute(f"SET app.current_tenant_id = '{request.tenant_id}'")

        # Check if already exists
        existing = await conn.fetchrow("""
            SELECT id, opted_out_at FROM dnc_list
            WHERE tenant_id = $1 AND phone_number = $2
        """, request.tenant_id, request.phone_number)

        if existing:
            # Already in DNC list - idempotent operation
            cache_key = f"dnc:{request.tenant_id}:{request.phone_number}"
            await redis_client.delete(cache_key)

            return AddDncResponse(
                dnc_id=existing['id'],
                phone_number=request.phone_number,
                opted_out_at=existing['opted_out_at'],
                cache_invalidated=True
            )

        # Insert new DNC entry
        row = await conn.fetchrow("""
            INSERT INTO dnc_list (
                tenant_id, phone_number, source, reason, opted_out_at
            ) VALUES ($1, $2, $3, $4, NOW())
            RETURNING id, opted_out_at
        """, request.tenant_id, request.phone_number, request.source, request.reason)

        # Invalidate Redis cache (NFR-004: immediate propagation)
        cache_key = f"dnc:{request.tenant_id}:{request.phone_number}"
        await redis_client.delete(cache_key)

        print(f"âœ… DNC added: {request.phone_number} (tenant: {request.tenant_id}, source: {request.source})")

        return AddDncResponse(
            dnc_id=row['id'],
            phone_number=request.phone_number,
            opted_out_at=row['opted_out_at'],
            cache_invalidated=True
        )


@app.get("/api/v1/dnc/check/{tenant_id}/{phone_number}", response_model=CheckDncResponse)
async def check_dnc(tenant_id: UUID, phone_number: str):
    """
    Check if phone number is in DNC list (Do-Not-Call)

    - CR-002: Pre-call DNC check (100% coverage)
    - NFR-004: Response time P95 <20ms (with Redis cache)
    - Cache-aside pattern: Redis (TTL 5 min) â†’ PostgreSQL fallback

    Cache Strategy:
    1. Check Redis cache first (dnc:{tenant_id}:{phone_number})
    2. If cache miss â†’ query PostgreSQL + populate cache (TTL 5 min)
    3. Return is_dnc boolean + metadata
    """
    cache_key = f"dnc:{tenant_id}:{phone_number}"

    # 1. Check Redis cache (fast path)
    cached = await redis_client.get(cache_key)
    if cached:
        dnc_data = json.loads(cached)
        return CheckDncResponse(
            phone_number=phone_number,
            is_dnc=dnc_data['is_dnc'],
            opted_out_at=datetime.fromisoformat(dnc_data['opted_out_at']) if dnc_data.get('opted_out_at') else None,
            source=dnc_data.get('source'),
            cache_hit=True
        )

    # 2. Cache miss â†’ query PostgreSQL (slow path)
    async with db_pool.acquire() as conn:
        # Set RLS context
        await conn.execute(f"SET app.current_tenant_id = '{tenant_id}'")

        row = await conn.fetchrow("""
            SELECT opted_out_at, source
            FROM dnc_list
            WHERE tenant_id = $1 AND phone_number = $2
        """, tenant_id, phone_number)

        if row:
            # Found in DNC list â†’ cache positive result
            dnc_data = {
                'is_dnc': True,
                'opted_out_at': row['opted_out_at'].isoformat(),
                'source': row['source']
            }
            await redis_client.setex(cache_key, DNC_CACHE_TTL, json.dumps(dnc_data))

            return CheckDncResponse(
                phone_number=phone_number,
                is_dnc=True,
                opted_out_at=row['opted_out_at'],
                source=row['source'],
                cache_hit=False
            )
        else:
            # NOT in DNC list â†’ cache negative result
            dnc_data = {'is_dnc': False}
            await redis_client.setex(cache_key, DNC_CACHE_TTL, json.dumps(dnc_data))

            return CheckDncResponse(
                phone_number=phone_number,
                is_dnc=False,
                cache_hit=False
            )


@app.delete("/api/v1/dnc/remove/{tenant_id}/{phone_number}", status_code=204)
async def remove_dnc(tenant_id: UUID, phone_number: str):
    """
    Remove phone number from DNC list (ADMIN ONLY)

    WARNING: This endpoint should only be used for GDPR Right to Erasure (Art. 17)
    or manual corrections. Normal opt-out is permanent.
    """
    async with db_pool.acquire() as conn:
        # Set RLS context
        await conn.execute(f"SET app.current_tenant_id = '{tenant_id}'")

        # Delete from PostgreSQL
        await conn.execute("""
            DELETE FROM dnc_list
            WHERE tenant_id = $1 AND phone_number = $2
        """, tenant_id, phone_number)

        # Invalidate cache
        cache_key = f"dnc:{tenant_id}:{phone_number}"
        await redis_client.delete(cache_key)

        print(f"âš ï¸  DNC removed: {phone_number} (tenant: {tenant_id})")

    return None


@app.get("/api/v1/dnc/list/{tenant_id}")
async def list_dnc(
    tenant_id: UUID,
    limit: int = 100,
    offset: int = 0,
    source: Optional[str] = None
):
    """
    List all DNC entries for a tenant (paginated)

    - Admin/reporting endpoint
    - Supports filtering by source (CALL, MANUAL, IMPORT)
    """
    query = "SELECT * FROM dnc_list WHERE tenant_id = $1"
    params = [tenant_id]
    param_count = 1

    if source:
        param_count += 1
        query += f" AND source = ${param_count}"
        params.append(source)

    query += f" ORDER BY opted_out_at DESC LIMIT ${param_count + 1} OFFSET ${param_count + 2}"
    params.extend([limit, offset])

    async with db_pool.acquire() as conn:
        # Set RLS context
        await conn.execute(f"SET app.current_tenant_id = '{tenant_id}'")

        rows = await conn.fetch(query, *params)
        entries = [dict(row) for row in rows]

    return {"dnc_entries": entries, "total": len(entries), "limit": limit, "offset": offset}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

