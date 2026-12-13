# API Documentation — `/api/v1`

Interactive OpenAPI/Swagger documentation is served at `/docs` and `/redoc`.

## Endpoints Summary

### Health
- `GET /api/v1/health` — Liveness check.
- `GET /api/v1/health/ready` — Readiness check (verifies DB connectivity and reports active AI provider).

### Simulation
- `GET /api/v1/simulation/scenarios` — List available patrol scenarios.
- `POST /api/v1/simulation/start` — Start a scenario (`scenario_id`, `speed_multiplier`, `drone_id`).
- `POST /api/v1/simulation/pause` — Pause active simulation.
- `POST /api/v1/simulation/resume` — Resume paused simulation.
- `POST /api/v1/simulation/stop` — Stop active simulation.
- `POST /api/v1/simulation/reset?clear_data=true` — Reset simulation state and optionally clear recorded data.
- `POST /api/v1/simulation/replay` — Replay the last/default scenario from frame 0.
- `GET /api/v1/simulation/status` — Current simulation status, progress, and latest frame.
- `GET /api/v1/simulation/sessions` — Historical simulation sessions.

### Frames
- `POST /api/v1/frames/ingest` — Idempotently ingest a frame + optional telemetry through the full pipeline.
- `GET /api/v1/frames` — Paginated frame list (`zone`, `object_type`, `q`).
- `GET /api/v1/frames/search` — Multi-criteria search (`frame_id`, `zone`, `object_type`, `category`, `color`, `brand`, `event_type`, `alert_severity`, `start_time`, `end_time`, `q`).
- `GET /api/v1/frames/{frame_id}` — Full frame detail including telemetry, objects, related events, and alerts.

### Events
- `GET /api/v1/events` — Paginated correlated events (`event_type`, `zone`, `status`, `start_time`, `end_time`, `q`).
- `GET /api/v1/events/timeline` — Chronological event timeline.
- `GET /api/v1/events/{event_id}` — Single event detail.

### Alerts & Rules
- `GET /api/v1/alerts` — Paginated alerts (`severity`, `status`, `location`).
- `GET /api/v1/alerts/{alert_id}` — Alert detail.
- `PATCH /api/v1/alerts/{alert_id}/acknowledge` — Transition alert to `acknowledged`.
- `PATCH /api/v1/alerts/{alert_id}/resolve` — Transition alert to `resolved`.
- `GET /api/v1/alerts/rules` — List configurable alert rules.
- `PATCH /api/v1/alerts/rules/{rule_id}` — Enable/disable rule or update parameters.

### Analytics, Summary & AI Assistant
- `GET /api/v1/analytics/overview` — Live KPI counts and zone/object distributions.
- `GET /api/v1/analytics/activity` — Zone-level frame, event, and alert counts.
- `GET /api/v1/analytics/vehicles` — Tracked vehicle activity summary.
- `GET /api/v1/analytics/alerts` — Alert counts by severity, status, and rule.
- `GET /api/v1/summary/daily` — Daily surveillance summary grounded in DB records.
- `POST /api/v1/assistant/chat` — Query the tool-based AI Security Assistant.
- `GET /api/v1/assistant/history` — Retrieve conversation history.
