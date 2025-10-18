.PHONY: help migrate test lint build up down start-dev logs clean health

help:
	@echo "Autocalyst M0 Foundation - Makefile"
	@echo "================================================"
	@echo "Available targets:"
	@echo "  start-dev  - Start development environment (recommended)"
	@echo "  migrate    - Run database migrations"
	@echo "  test       - Run tests"
	@echo "  lint       - Run linters"
	@echo "  build      - Build Docker images"
	@echo "  up         - Start all services"
	@echo "  down       - Stop all services"
	@echo "  logs       - View logs from all services"
	@echo "  health     - Check health of all services"
	@echo "  clean      - Remove all containers and volumes"

start-dev:
	@echo "🚀 Starting Autocalyst M0 Development Environment..."
	@bash scripts/start-dev.sh || scripts\start-dev.bat

migrate:
	@echo "🔄 Running database migrations..."
	@export DATABASE_URL="postgresql://autocalyst:autocalyst_dev_password@localhost:5432/autocalyst" && \
	python scripts/run_migrations.py

test:
	@echo "🧪 Running tests..."
	@pytest tests/ -v --cov=services --cov-report=term

lint:
	@echo "🔍 Running linters..."
	@ruff check services/ || true
	@black --check services/ || true

build:
	@echo "🔨 Building Docker images..."
	@docker-compose build

up:
	@echo "⬆️  Starting all services..."
	@docker-compose up -d

down:
	@echo "⬇️  Stopping all services..."
	@docker-compose down

logs:
	@echo "📝 Viewing logs (Ctrl+C to exit)..."
	@docker-compose logs -f

health:
	@echo "🔍 Checking service health..."
	@echo "Event Store API:"
	@curl -s http://localhost:8001/health | python -m json.tool || echo "❌ Event Store API not responding"
	@echo ""
	@echo "DNC Manager API:"
	@curl -s http://localhost:8002/health | python -m json.tool || echo "❌ DNC Manager API not responding"

clean:
	@echo "🧹 Cleaning up containers and volumes..."
	@docker-compose down -v
	@echo "✅ Cleanup complete"
