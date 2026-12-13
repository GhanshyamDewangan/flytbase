# Feature Specification — Drone Security Analyst

## 1. Monitored Industrial Property Zones
- `Main Gate`
- `Parking Area`
- `Warehouse` (configured restricted zone)
- `Garage`
- `Boundary Area` (monitored during nighttime restricted hours)
- `Loading Zone`

## 2. Core Functional Features
1. **Drone Simulation Engine**: Backend-managed state machine (`idle`, `running`, `paused`, `stopped`, `completed`, `failed`) with 3 scenarios (`full_day_patrol`, `nighttime_intrusion`, `incomplete_telemetry_edge`), speed multiplier (`0.25x`–`20x`), and idempotent frame ingestion.
2. **AI Perception Engine**: Extracts object type, category, color, brand/model (strictly only when stated), activities, location context, and explicit `confirmed_attributes` vs `unknown_attributes`.
3. **Telemetry & Video Correlation**: Links `VideoFrame` and `TelemetryRecord` by `frame_id`, `drone_id`, and timestamp drift (`<= 15s`), flagging missing telemetry as `incomplete_context`.
4. **Temporal Event Correlation**: Groups consecutive observations of tracked entities within a 20-minute window into `Event` records with `zones_visited` and human-readable summaries.
5. **Security Rule Engine**: 4 configurable rules (`RULE_NIGHTTIME_LOITERING`, `RULE_RESTRICTED_AREA_ENTRY`, `RULE_NIGHTTIME_BOUNDARY_ACTIVITY`, `RULE_REPEATED_VEHICLE_ENTRY`) with duplicate alert suppression and `active` -> `acknowledged` -> `resolved` lifecycle.
6. **Frame Indexing & Search**: Multi-criteria search across frames, objects, zones, timestamps, events, and alert severities.
7. **Agentic AI Security Assistant**: Read-only tool-based Q&A citing `frame_id`s and timestamps, with prompt-injection protection and explicit empty-result handling.
8. **Daily Surveillance Summary**: Database-backed daily narrative and structured counts with explicit `sufficient_data` gating.
9. **SaaS Dashboard**: 9-page React + TypeScript interface connected to live backend APIs.
