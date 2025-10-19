"""
Autocalyst M2 - Disclosure Audit (TCK-019)
Daily audit job to detect disclosure misses and emit alerts

Usage:
    python audit.py --tenant-id <UUID>
"""

import asyncio
import asyncpg
import httpx
import os
import sys
from datetime import datetime, timedelta
from uuid import UUID

# Service URLs
EVENT_STORE_URL = os.getenv('EVENT_STORE_URL', 'http://localhost:8001')

async def audit_disclosure_compliance(tenant_id: UUID, lookback_days: int = 1):
    """
    TCK-019: Audit disclosure compliance for a tenant

    Query:
    - Count calls with outcome = CONNECTED_QUALIFIED_BOOKED OR handover_status != 'NONE'
    - Count calls WITHOUT disclosure_flag = true
    - If miss_rate > 0.1% → Emit ALERT_DISCLOSURE_MISS event

    Args:
        tenant_id: Tenant UUID to audit
        lookback_days: Number of days to look back (default: 1)

    Returns:
        - total_calls: Total calls requiring disclosure
        - disclosure_misses: Calls without disclosure_flag
        - miss_rate: Percentage (0-100)
        - alert_created: True if alert was emitted
    """
    database_url = os.getenv('DATABASE_URL', 'postgresql://autocalyst:autocalyst_dev_password@localhost:5432/autocalyst')
    conn = await asyncpg.connect(database_url)

    try:
        await conn.execute(f"SET app.current_tenant_id = '{tenant_id}'")

        # Calculate time window
        cutoff_ts = datetime.utcnow() - timedelta(days=lookback_days)

        # Query: Total calls requiring disclosure (CONNECTED + BOOKED or HANDOVER)
        total_calls = await conn.fetchval("""
            SELECT COUNT(DISTINCT lead_id) FROM events
            WHERE tenant_id = $1
              AND timestamp >= $2
              AND (
                  outcome = 'CONNECTED_QUALIFIED_BOOKED'
                  OR handover_status != 'NONE'
              )
        """, tenant_id, cutoff_ts)

        # Query: Calls WITHOUT disclosure_flag = true
        disclosure_misses = await conn.fetchval("""
            SELECT COUNT(DISTINCT lead_id) FROM events
            WHERE tenant_id = $1
              AND timestamp >= $2
              AND (
                  outcome = 'CONNECTED_QUALIFIED_BOOKED'
                  OR handover_status != 'NONE'
              )
              AND (disclosure_flag IS NULL OR disclosure_flag = FALSE)
        """, tenant_id, cutoff_ts)

        # Calculate miss rate
        if total_calls == 0:
            miss_rate = 0.0
        else:
            miss_rate = (disclosure_misses / total_calls) * 100

        print(f"📊 Disclosure Audit for tenant {tenant_id}")
        print(f"   Lookback: {lookback_days} days (since {cutoff_ts.isoformat()})")
        print(f"   Total calls requiring disclosure: {total_calls}")
        print(f"   Disclosure misses: {disclosure_misses}")
        print(f"   Miss rate: {miss_rate:.2f}%")

        alert_created = False

        # TCK-019: If miss_rate > 0.1% → Emit ALERT_DISCLOSURE_MISS
        if miss_rate > 0.1:
            alert_id = await conn.fetchval("""
                INSERT INTO alert_events (
                    tenant_id, alert_type, severity, message, context, created_at
                ) VALUES (
                    $1, 'ALERT_DISCLOSURE_MISS', 'CRITICAL',
                    $2, $3, NOW()
                ) RETURNING alert_id
            """, tenant_id,
                f"Disclosure compliance violation: {miss_rate:.2f}% miss rate (threshold: 0.1%)",
                f'{{"total_calls": {total_calls}, "disclosure_misses": {disclosure_misses}, "miss_rate": {miss_rate}, "lookback_days": {lookback_days}}}'
            )

            print(f"🚨 ALERT_DISCLOSURE_MISS emitted: {alert_id}")
            alert_created = True
        else:
            print(f"✅ Disclosure compliance OK (miss rate {miss_rate:.2f}% <= 0.1%)")

        return {
            "tenant_id": str(tenant_id),
            "total_calls": total_calls,
            "disclosure_misses": disclosure_misses,
            "miss_rate": miss_rate,
            "alert_created": alert_created,
            "lookback_days": lookback_days
        }

    finally:
        await conn.close()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="TCK-019: Disclosure Compliance Audit")
    parser.add_argument("--tenant-id", type=str, required=True, help="Tenant UUID to audit")
    parser.add_argument("--lookback-days", type=int, default=1, help="Number of days to look back (default: 1)")

    args = parser.parse_args()

    try:
        tenant_id = UUID(args.tenant_id)
    except ValueError:
        print(f"❌ Invalid tenant-id: {args.tenant_id}")
        sys.exit(1)

    result = asyncio.run(audit_disclosure_compliance(tenant_id, args.lookback_days))
    print(f"\n✅ Audit complete: {result}")
