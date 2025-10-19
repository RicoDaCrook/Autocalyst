@echo off
REM Autocalyst M0 Development Environment Startup Script (Windows)
REM Start PostgreSQL, Redis, and microservices with migrations

echo 🚀 Autocalyst M0 Foundation - Development Environment Startup
echo ================================================================
echo.

REM Step 1: Start PostgreSQL and Redis
echo 1️⃣  Starting PostgreSQL and Redis...
docker-compose up -d postgres redis

echo ⏳ Waiting for PostgreSQL to be ready...
timeout /t 10 /nobreak >nul

echo ✅ PostgreSQL and Redis started
echo.

REM Step 2: Run database migrations
echo 2️⃣  Running database migrations...
set DATABASE_URL=postgresql://autocalyst:autocalyst_dev_password@localhost:5432/autocalyst
python scripts\run_migrations.py

REM Step 3: Start microservices
echo.
echo 3️⃣  Starting microservices (Event Store, DNC Manager)...
docker-compose up -d event-store dnc-manager

echo ⏳ Waiting for services to be ready...
timeout /t 5 /nobreak >nul

echo.
echo ✅ Autocalyst M0 Development Environment is ready!
echo ================================================================
echo.
echo 📊 Service URLs:
echo    - Event Store API:  http://localhost:8001/docs
echo    - DNC Manager API:  http://localhost:8002/docs
echo    - PostgreSQL:       localhost:5432 (user: autocalyst, db: autocalyst)
echo    - Redis:            localhost:6379
echo.
echo 🔍 Health Checks:
echo    curl http://localhost:8001/health
echo    curl http://localhost:8002/health
echo.
echo 🛑 To stop all services: docker-compose down
echo 📝 To view logs: docker-compose logs -f
echo.
