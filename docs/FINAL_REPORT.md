# Final Engineering Report — Drone Security Analyst

## 1. Problem Statement
Docked autonomous security drones generate continuous video and telemetry streams across industrial properties. Operators need an intelligent system that perceives objects/activities, correlates observations with telemetry and across time, triggers explainable security alerts, indexes every frame, and supports natural-language investigation without hallucinating events.

## 2. Proposed Solution
**Drone Security Analyst** is a modular, simulation-first surveillance intelligence platform combining:
- A backend-managed **Drone Simulation Engine** with realistic multi-zone scenarios.
- A provider-independent **AI Perception Layer** with deterministic fallback.
- **Telemetry & Temporal Event Correlation** that links observations across frames.
- A **Deterministic Security Rule Engine** with duplicate suppression and lifecycle tracking.
- A **Tool-Based AI Security Assistant** strictly grounded in persisted database records.
- A 9-page **React + TypeScript SaaS Dashboard**.

## 3. System Architecture & Technology Choices
- **Backend**: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, `httpx`, `pytest`.
- **Database**: PostgreSQL primary schema (12 normalized tables with `PortableJSON` -> `JSONB` on PostgreSQL, `JSON` on SQLite fallback).
- **Frontend**: React 18, TypeScript (strict), Vite, Tailwind CSS, TanStack Query, React Router, Recharts, Lucide Icons.

## 4. Data Pipeline & AI Perception
Frames enter `FrameProcessingPipeline.process_frame()` idempotently, pass through `PerceptionProvider` (logged in `ai_processing_logs`), correlate with `TelemetryRecord` via `TelemetryCorrelationService` (flagging missing telemetry as `incomplete_context`), group into `Event` records via `TemporalEventCorrelationService`, and evaluate against `alert_rules` via `SecurityRuleEngine`.

## 5. Testing & Experiments Summary
- **Automated Tests**: `13/13` passed in `2.87s` (`pytest -v`), covering unit validation, perception attribute discipline, LLM fallback, prompt-injection guards, and all 10 mandatory E2E scenarios.
- **Frontend Build**: `tsc -b && vite build` succeeded with 0 errors.
- **Reproducible Experiments** (`scripts/run_experiments.py`):
  - `full_day_patrol`: 12 frames -> 7 correlated events -> 4 alerts.
  - Loitering threshold sensitivity: `180s` (3 alerts), `300s` (3 alerts), `420s` (2 alerts).
  - Missing telemetry edge case: 1/3 frames explicitly flagged `incomplete_context`.

## 6. Known Limitations & Future Work
See `docs/LIMITATIONS_AND_FUTURE_WORK.md` for simulation boundaries, real-video CV extension (`FutureVisionPerceptionProvider`), and camera/gimbal geolocation calibration requirements.
