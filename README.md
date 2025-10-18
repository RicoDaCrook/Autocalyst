# Autocalyst MVP

AI-gestützte Outbound-Call-Plattform für B2B-Lead-Qualifizierung und autonome Terminbuchung.

## Dokumentation

- **Product Requirements:** [docs/prd.md](docs/prd.md) (v0.2 FINAL)
- **Architecture:** [docs/architecture.md](docs/architecture.md) (v0.2 FINAL)
- **Technical Specification:** [docs/tech-spec.md](docs/tech-spec.md) (v0.2 FINAL)
- **Implementation Plan:** [docs/implementation-plan.md](docs/implementation-plan.md) (DRAFT v0.1)

## Quick Start

```bash
# 1. Start development environment (recommended)
make start-dev

# Or step-by-step:
# Start PostgreSQL and Redis
docker-compose up -d postgres redis

# Run database migrations
make migrate

# Start microservices
docker-compose up -d event-store dnc-manager

# 2. Verify services are running
make health

# 3. Access API documentation
# Event Store API:       http://localhost:8001/docs
# DNC Manager API:       http://localhost:8002/docs
# Lead Queue Manager:    http://localhost:8003/docs
# Orchestrator API:      http://localhost:8004/docs

# 4. View logs
make logs

# 5. Run tests
make test

# 6. Stop all services
make down
```

## Project Structure

```
Autocalyst/
├── docs/                    # Documentation (PRD, Architecture, Tech Spec)
├── services/                # Microservices (Orchestrator, DNC Manager, etc.)
│   ├── orchestrator/        # Orchestrator Engine
│   ├── dnc-manager/         # DNC List Manager
│   ├── event-store/         # Event Store API
│   ├── campaign-scheduler/  # Campaign Scheduler
│   ├── telephony-gateway/   # Telephony Gateway
│   └── calendar-integration/# Calendar Integration
├── infrastructure/          # Infrastructure as Code (Terraform, Kubernetes)
├── tests/                   # Integration & E2E tests
└── docker-compose.yml       # Development environment
```

## Current Phase

**✅ M0: Foundation (Woche 1–2) — COMPLETED**
- [x] Git repo setup
- [x] DB Schema (events, leads, dnc_list, handovers, calendars)
- [x] Event Store API (emit + query)
- [x] DNC List Manager (Redis + PostgreSQL)
- [x] CI/CD pipeline (GitHub Actions)
- [x] Docker Compose dev environment

**📋 See [M0-VERIFICATION.md](M0-VERIFICATION.md) for M0 exit criteria verification.**

---

**✅ M1: Orchestrator & Telephony (Woche 3–6) — COMPLETED (Skeleton)**
- [x] Conversation Orchestrator (state machine, event emission)
- [x] LLM Pipeline (GPT-4 Turbo, streaming, function calling)
- [x] Lead Queue Manager (DNC check, business-hours gate, retry scheduling)
- [x] Phase-specific prompts (9 conversation phases with KI-Disclosure)
- [x] Environment variables & secrets management (.env.example)
- [x] Docker Compose integration (orchestrator + lead-queue services)
- [ ] Twilio integration (deferred to M2 - requires credentials + webhooks)
- [ ] Deepgram integration (deferred to M2 - requires STT/TTS module)

**📋 See [M1-VERIFICATION.md](M1-VERIFICATION.md) for M1 exit criteria verification.**

**Next:** M2: Telephony Integration (Woche 7–10) — Twilio + Deepgram + Real-time Audio Pipeline

## Requirements

- **Compliance:** DE-only, DSGVO/GDPR (Art. 6(1)(f)), DNC 100%, KI-Disclosure 100%
- **Business-Hours:** Mo–Fr 08:00–18:00 CET/CEST
- **Retry-Timings:** Attempt 1→2 = T+3–4h, Attempt 2→3 = T+48h
- **SLOs:** STT P95<500ms, Orchestrator P95<1.5s, Uptime 99.0% rolling 7-day

## License

Proprietary - All Rights Reserved
