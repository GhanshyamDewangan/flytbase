# System Architecture — Drone Security Analyst

## 1. High-Level Pipeline

```
Drone Simulator (Scenarios + Clock + Idempotent Frame/Telemetry Emitter)
        │
        ▼
Input Validation & Normalization (Pydantic v2 Schemas)
        │
        ▼
Frame Processing Pipeline (Async Orchestrator + DB Transaction)
        │
        ├──► AI Perception Layer (PerceptionProvider)
        │       ├── SimulatedTextPerceptionProvider (Deterministic, zero-key)
        │       ├── LLMPerceptionProvider (Anthropic / OpenAI / Groq + Fallback)
        │       └── FutureVisionPerceptionProvider (OpenCV / YOLO / VLM interface)
        │
        ├──► Telemetry & Video Correlation Service
        │       └── Associates frame_id, drone_id, timestamp -> monitored_zone
        │       └── Flags missing/mismatched telemetry as incomplete_context
        │
        ▼
Temporal Event Correlation Engine
        │   (Object observation history, entity grouping, zone transitions, lifecycle)
        ▼
Event Storage (PostgreSQL / SQLite dev fallback)
        │
        ├──────────────────────────┐
        ▼                          ▼
Security Rule Engine          Frame Indexing & Search
  (4 Configurable Rules,        (Indexed frames, objects,
   Dedup, Severity, Status)      telemetry, events, alerts)
        │                          │
        ▼                          ▼
Alert Storage                 Search & Retrieval API
        │                          │
        └───────────┬──────────────┘
                    ▼
        Agentic AI Security Assistant
          (Read-only Tool Registry + Evidence Grounding)
                    │
                    ▼
        FastAPI REST API (/api/v1/*)
                    │
                    ▼
        React + TypeScript SaaS Dashboard
```

## 2. Layered Backend Architecture

- **`app/core/`**: Environment configuration (`pydantic-settings`), structured JSON logging, centralized exception handlers, CORS, request-size & rate-limit middleware, and database session/engine lifecycle.
- **`app/models/`**: SQLAlchemy 2.0 ORM models for all 11 normalized tables (`drones`, `telemetry_records`, `video_frames`, `detected_objects`, `object_observations`, `events`, `event_observations`, `alert_rules`, `alerts`, `simulation_sessions`, `ai_processing_logs`).
- **`app/schemas/`**: Strict Pydantic v2 DTOs separating API contracts from ORM models.
- **`app/repositories/`**: Data-access layer encapsulating SQLAlchemy queries, pagination, and transactions.
- **`app/providers/`**: Provider-independent AI abstraction for perception and assistant synthesis (Anthropic, OpenAI, Groq, and deterministic fallback) with retries, timeouts, prompt versioning, and structured output validation.
- **`app/simulation/`**: Stateful backend simulation engine managing scenarios, playback speed, pause/resume/stop/reset/replay, and idempotent frame/telemetry generation.
- **`app/processing/`**: Frame ingestion pipeline coordinating perception, telemetry correlation, event correlation, rule evaluation, and persistence.
- **`app/rules/`**: Deterministic security rule engine with configurable parameters, duplicate suppression, and explainable alert reasons.
- **`app/agents/`**: Tool-calling AI Security Assistant restricted to read-only repository tools, preventing arbitrary SQL execution and enforcing citation of `frame_id` and `timestamp`.
- **`app/services/`**: Application services for analytics, daily summaries, frame search, alerts, events, and simulation control.
- **`app/api/v1/`**: Versioned FastAPI routers with OpenAPI documentation.

## 3. Simulation vs. Production Boundary

| Capability | Current Implementation | Future Production Extension |
|---|---|---|
| Frame Input | Textual frame descriptions (`SimulatedTextPerceptionProvider`) | RTSP/WebRTC video stream + OpenCV frame sampler |
| Object Detection | Deterministic NLP + optional LLM structured extraction | YOLOv8/v11 + VLM (`FutureVisionPerceptionProvider`) |
| Geolocation | Drone GPS mapped to 6 predefined property zones | Camera intrinsics, gimbal pitch/yaw, DEM ray-casting |
| Persistence | PostgreSQL schema + Alembic (SQLite dev fallback) | Partitioned PostgreSQL + S3/MinIO object storage for clips |
| Ingestion | Async FastAPI pipeline + background simulation loop | Kafka/NATS message broker + horizontally scaled workers |
