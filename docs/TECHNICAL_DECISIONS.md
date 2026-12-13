# Technical Decisions — Drone Security Analyst

## TD-01: Primary Database & Local Fallback Strategy
- **Decision**: Design the schema, migrations (Alembic), and queries for **PostgreSQL** as the primary database, while supporting **SQLite** (`aiosqlite` / `sqlite3`) as an automatic local-development fallback when `DATABASE_URL` points to SQLite or PostgreSQL is unavailable.
- **Rationale**: The target deployment stack is PostgreSQL + Docker Compose. However, local developer environments without Docker/PostgreSQL installed must still run migrations, tests, and the full application cleanly. Using SQLAlchemy 2.0 `JSON().with_variant(JSONB, "postgresql")` and standard SQL types ensures identical behavior across both engines.

## TD-02: Provider-Independent AI Layer with Deterministic Fallback
- **Decision**: Abstract perception and assistant synthesis behind provider interfaces (`PerceptionProvider`, `LLMClient`) supporting Anthropic, OpenAI, and Groq via `httpx` with Pydantic v2 validation, exponential backoff retries, and configurable timeouts. Always provide a deterministic rule/NLP-based fallback (`SimulatedTextPerceptionProvider` and deterministic evidence synthesizer).
- **Rationale**: Core surveillance, rule evaluation, and assistant data retrieval must never fail or fabricate results when external LLM API keys are absent or providers experience outages.

## TD-03: Deterministic Security Rule Engine Over Pure LLM Alerting
- **Decision**: Execute security rules (`Nighttime Loitering`, `Restricted Area Entry`, `Nighttime Boundary Activity`, `Repeated Vehicle Entry`) deterministically in Python against correlated events and timestamps, using AI only for natural-language summarization and operator Q&A.
- **Rationale**: Security alerting requires reproducibility, auditability, explainable `reason` strings, and zero hallucinated alerts.

## TD-04: Controlled Entity Identity vs. Ambiguous Observations
- **Decision**: Track `entity_key` (e.g., `veh:blue-ford-f150`, `person:gate-01`) when frame observations provide consistent identifying attributes or controlled simulation IDs, while marking ambiguous observations (e.g., an unidentified person in a distant frame) as `tracking_confidence = "low"` without forcing false cross-frame identity merges.
- **Rationale**: Avoids overclaiming persistent multi-camera/multi-frame re-identification where visual evidence is insufficient.

## TD-05: Read-Only Tool-Based AI Assistant (No Raw SQL Generation)
- **Decision**: Restrict the AI Security Assistant to 8 typed, read-only service tools (`search_frames`, `search_events`, `search_alerts`, `get_vehicle_activity`, `get_location_activity`, `get_daily_summary`, `get_event_timeline`, `get_simulation_status`).
- **Rationale**: Prevents SQL injection, prompt-injection data exfiltration, and hallucinated counts by forcing all factual answers through validated database queries.

## TD-06: Backend-Managed Simulation State
- **Decision**: Manage simulation lifecycle (`idle`, `running`, `paused`, `stopped`, `completed`) and frame cursor in the backend (`SimulationManager` + `simulation_sessions` table) using an `asyncio` background task, rather than frontend timers.
- **Rationale**: Ensures idempotent frame processing, persistent session history, and consistent state across multiple connected dashboard clients.
