#!/usr/bin/env python3
"""
Database migration runner for Autocalyst
Applies SQL migrations from migrations/ directory in order
"""

import asyncio
import asyncpg
import os
import sys
from pathlib import Path


async def run_migrations():
    """Apply all SQL migrations to the database"""
    database_url = os.getenv('DATABASE_URL', 'postgresql://autocalyst:autocalyst_dev_password@localhost:5432/autocalyst')

    print(f"🔄 Connecting to database...")
    conn = await asyncpg.connect(database_url)

    try:
        # Get migrations directory
        migrations_dir = Path(__file__).parent.parent / 'migrations'

        if not migrations_dir.exists():
            print(f"❌ Migrations directory not found: {migrations_dir}")
            sys.exit(1)

        # Get all .sql files sorted by name
        migration_files = sorted(migrations_dir.glob('*.sql'))

        if not migration_files:
            print(f"⚠️  No migration files found in {migrations_dir}")
            return

        print(f"📂 Found {len(migration_files)} migration file(s)")

        for migration_file in migration_files:
            print(f"🔄 Applying migration: {migration_file.name}")

            # Read migration SQL
            sql = migration_file.read_text(encoding='utf-8')

            # Execute migration
            try:
                await conn.execute(sql)
                print(f"✅ Applied migration: {migration_file.name}")
            except asyncpg.exceptions.DuplicateTableError as e:
                print(f"⚠️  Migration {migration_file.name} already applied (table exists): {e}")
            except Exception as e:
                print(f"❌ Failed to apply migration {migration_file.name}: {e}")
                raise

        print(f"✅ All migrations applied successfully")

    finally:
        await conn.close()


if __name__ == '__main__':
    asyncio.run(run_migrations())
