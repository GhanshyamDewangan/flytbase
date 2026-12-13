# Data Model — Drone Security Analyst

## Relational Schema (PostgreSQL Primary / SQLite Local Fallback)

All JSON columns use `PortableJSON` (`JSONB` on PostgreSQL, `JSON` on SQLite).

| Table | Purpose | Key Indexes / Constraints |
|---|---|---|
| `drones` | Registered docked drones | PK `id` |
| `simulation_sessions` | Backend simulation run state & progress | FK `drone_id` |
| `telemetry_records` | Drone GPS, altitude, heading, speed, status, zone | Unique `(frame_id, drone_id)`, indexes on `drone_id`, `timestamp`, `monitored_zone` |
| `video_frames` | Indexed frame metadata, description, context status | PK `frame_id`, unique `telemetry_id`, indexes on `captured_at`, `drone_id`, `monitored_zone`, `session_id` |
| `detected_objects` | Structured objects extracted per frame | FK `frame_id`, indexes on `frame_id`, `object_type`, `category` |
| `object_observations` | Temporal observation instances with `entity_key` | FK `frame_id`, `detected_object_id`, indexes on `entity_key`, `observed_at`, `zone` |
| `events` | Correlated multi-frame security/activity events | PK `event_id`, indexes on `start_time`, `primary_zone`, `status`, `event_type` |
| `event_observations` | Join table linking `events` and `object_observations` | Unique `(event_id, observation_id)` |
| `alert_rules` | Configurable security rule definitions & parameters | PK `rule_id` |
| `alerts` | Triggered alerts with reason, evidence, and lifecycle | PK `alert_id`, indexes on `dedup_key`, `severity`, `status`, `triggered_at` |
| `ai_processing_logs` | Audit log of perception provider, latency, fallback | FK `frame_id`, index on `frame_id` |
| `assistant_messages` | Persisted AI assistant conversation history | Index on `session_id` |
