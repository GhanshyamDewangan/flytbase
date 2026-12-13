# Implementation Plan — Drone Security Analyst

## Overview

This document defines the phased engineering plan for **Drone Security Analyst – Agentic AI Surveillance Intelligence Platform**, a simulation-first, production-structured surveillance intelligence system for a docked security drone monitoring an industrial/commercial property.

## Phase Breakdown

### Phase 1: Inspection, Architecture & Technical Decisions
- Inspect workspace (`c:\Users\Ghanshyam\Desktop\flytbase`) and runtime environment (Python 3.12, `uv`, Node.js v24, npm v11; PostgreSQL/Docker not present locally, so SQLite fallback is enabled for local dev while PostgreSQL + Alembic remain primary).
- Author `docs/IMPLEMENTATION_PLAN.md`, `docs/ARCHITECTURE.md`, and `docs/TECHNICAL_DECISIONS.md`.

### Phase 2: Backend Foundation, Database Models & Migrations
- Scaffold `backend/` with `pyproject.toml`, `app/core/` (config, logging, exceptions, rate limiting, security), `app/models/` (11 normalized SQLAlchemy 2.0 tables), `app/schemas/` (Pydantic v2 request/response schemas), `app/repositories/`, and `migrations/` (Alembic).
- Configure dual-dialect compatibility (PostgreSQL primary with `JSONB` / SQLite fallback with `JSON` via SQLAlchemy `Variant`/`JSON().with_variant(JSONB, "postgresql")`).
- Implement `GET /api/v1/health` and `GET /api/v1/health/ready`, plus initial seed script/startup seeding for drones, zones, and default alert rules.

### Phase 3: Drone Simulation, AI Perception, Telemetry & Event Correlation
- Implement `app/simulation/`:
  - Configurable industrial property with 6 monitored zones (`Main Gate`, `Parking Area`, `Warehouse`, `Garage`, `Boundary Area`, `Loading Zone`).
  - Multiple scenarios (default full-day patrol, nighttime intrusion/loitering, repeated vehicle entry, missing-telemetry edge case).
  - Backend-managed simulation lifecycle (`start`, `pause`, `resume`, `stop`, `reset`, `replay`, configurable speed) with idempotent frame ingestion.
- Implement `app/providers/` & `app/services/perception_service.py`:
  - `PerceptionProvider` abstraction with `SimulatedTextPerceptionProvider` (deterministic NLP/pattern extraction without fabricating unstated attributes), `LLMPerceptionProvider` (Anthropic/OpenAI/Groq with Pydantic validation, retries, timeouts, and prompt-injection guards), and `FutureVisionPerceptionProvider` interface stub for OpenCV/YOLO/VLM.
  - Explicit `ai_processing_logs` recording provider, prompt version, latency, status, and fallback usage.
- Implement `app/services/correlation_service.py`:
  - Frame-to-telemetry association by `frame_id`, `drone_id`, and timestamp window.
  - Explicit `incomplete_context` handling when telemetry is missing or mismatched.
- Implement `app/services/event_correlation_service.py`:
  - Temporal grouping across consecutive frames, zone transition tracking, controlled entity IDs for known simulated identities, uncertainty preservation for ambiguous observations, and human-readable event summaries.

### Phase 4: Security Rule Engine, Alert Management, Frame Indexing & Search
- Implement `app/rules/`:
  - Deterministic, configurable rule engine supporting:
    1. `RULE_NIGHTTIME_LOITERING` (>5 min person presence in `Main Gate` during nighttime hours -> High)
    2. `RULE_RESTRICTED_AREA_ENTRY` (person in `Warehouse` restricted zone -> High)
    3. `RULE_NIGHTTIME_BOUNDARY_ACTIVITY` (person in `Boundary Area` during restricted hours -> Medium)
    4. `RULE_REPEATED_VEHICLE_ENTRY` (identifiable vehicle observed entering multiple times -> Info/Low, never auto-classified as threat)
  - Alert lifecycle (`active`, `acknowledged`, `resolved`), duplicate suppression window, rule enable/disable, and threshold configuration.
- Implement `app/services/search_service.py`:
  - Structured multi-criteria search across `video_frames`, `detected_objects`, `telemetry_records`, `events`, and `alerts` (by frame ID, timestamp/date range, object type/color/brand/model, zone, event type, alert severity).

### Phase 5: Agentic AI Assistant & Daily Video Summary
- Implement `app/agents/`:
  - Tool-based AI Security Assistant with 8 read-only backend tools (`search_frames`, `search_events`, `search_alerts`, `get_vehicle_activity`, `get_location_activity`, `get_daily_summary`, `get_event_timeline`, `get_simulation_status`).
  - Intent routing + LLM synthesis (when configured) + deterministic template/evidence synthesis fallback when no LLM key is present.
  - Strict grounding: cite `frame_id` and `timestamp`, never fabricate counts/events, return explicit "No matching records found" on empty results, and guard against prompt injection.
- Implement `app/services/summary_service.py`:
  - Daily surveillance summary computed from real DB records with explicit insufficient-data indicator when frame count is below threshold.

### Phase 6: React SaaS Dashboard
- Scaffold `frontend/` with Vite, React, TypeScript (strict), Tailwind CSS, React Router, TanStack Query, Lucide icons, and Recharts.
- Build 9 cohesive pages:
  1. Overview Dashboard
  2. Live Monitoring / Simulation
  3. Activity Timeline
  4. Frame Explorer
  5. Events Management
  6. Security Alerts
  7. Analytics
  8. AI Security Assistant
  9. Drone / Simulation Settings
- Connect every metric, table, chart, and action to live FastAPI endpoints.

### Phase 7: Testing & Experimentation
- Write unit, integration, and all 10 mandatory E2E scenario tests in `backend/tests/`.
- Run `pytest` and capture exact test counts and pass/fail results.
- Run reproducible experiments (loitering thresholds, alert deduplication, telemetry-missing resilience, deterministic vs LLM-assisted summaries) and document actual measured results in `docs/EXPERIMENTS.md` and `docs/TESTING_REPORT.md`.
- Build and verify frontend (`npm run build`, TypeScript check) and verify live end-to-end backend + frontend operation.

### Phase 8: Deployment & Final Documentation
- Create `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml` (with PostgreSQL), `.env.example`, `.dockerignore`, `.gitignore`, and `README.md`.
- Complete all required `docs/` files including `docs/FINAL_REPORT.md`.
