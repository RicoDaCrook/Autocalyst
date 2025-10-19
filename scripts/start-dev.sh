#!/bin/bash
# Autocalyst M0 Development Environment Startup Script
# Start PostgreSQL, Redis, and microservices with migrations

set -e

echo "🚀 Autocalyst M0 Foundation - Development Environment Startup"
echo "================================================================"

# Step 1: Start PostgreSQL and Redis
echo ""
echo "1️⃣  Starting PostgreSQL and Redis..."
docker-compose up -d postgres redis

# Wait for PostgreSQL to be ready
echo "⏳ Waiting for PostgreSQL to be ready..."
timeout 30 bash -c 'until docker-compose exec -T postgres pg_isready -U autocalyst > /dev/null 2>&1; do sleep 1; done'
echo "✅ PostgreSQL is ready"

# Wait for Redis to be ready
echo "⏳ Waiting for Redis to be ready..."
timeout 30 bash -c 'until docker-compose exec -T redis redis-cli ping > /dev/null 2>&1; do sleep 1; done'
echo "✅ Redis is ready"

# Step 2: Run database migrations
echo ""
echo "2️⃣  Running database migrations..."
export DATABASE_URL="postgresql://autocalyst:autocalyst_dev_password@localhost:5432/autocalyst"
python scripts/run_migrations.py

# Step 3: Start microservices
echo ""
echo "3️⃣  Starting microservices (Event Store, DNC Manager)..."
docker-compose up -d event-store dnc-manager

# Wait for services to be ready
echo "⏳ Waiting for services to be ready..."
sleep 5

echo ""
echo "✅ Autocalyst M0 Development Environment is ready!"
echo "================================================================"
echo ""
echo "📊 Service URLs:"
echo "   - Event Store API:  http://localhost:8001/docs"
echo "   - DNC Manager API:  http://localhost:8002/docs"
echo "   - PostgreSQL:       localhost:5432 (user: autocalyst, db: autocalyst)"
echo "   - Redis:            localhost:6379"
echo ""
echo "🔍 Health Checks:"
echo "   curl http://localhost:8001/health"
echo "   curl http://localhost:8002/health"
echo ""
echo "🛑 To stop all services: docker-compose down"
echo "📝 To view logs: docker-compose logs -f"
echo ""
