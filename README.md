---
title: Flytbase
emoji: 🛡️
colorFrom: blue
colorTo: slate
sdk: gradio
sdk_version: 6.33.0
python_version: '3.12'
app_file: app.py
pinned: false
---

# Drone Security Analyst — Agentic AI Surveillance Intelligence Platform

A production-structured, simulation-first AI surveillance platform for a docked security drone monitoring an industrial/commercial property.

## Key Capabilities
- **Backend-Managed Drone Simulation**: Multi-scenario patrol engine (`full_day_patrol`, `nighttime_intrusion`, `incomplete_telemetry_edge`) with start, pause, resume, stop, reset, replay, and configurable speed.
- **Provider-Independent AI Perception**: `PerceptionProvider` abstraction supporting OpenAI, Anthropic, Groq, and a zero-key deterministic `SimulatedTextPerceptionProvider`, plus `FutureVisionPerceptionProvider` for OpenCV/YOLO/VLM extension.
- **Telemetry & Temporal Event Correlation**: Associates frames with drone telemetry (flagging missing telemetry as `incomplete_context`) and groups consecutive observations into logical multi-zone events.
- **Deterministic Security Rule Engine**: Configurable rules for Nighttime Loitering, Restricted Area Entry, Nighttime Boundary Activity, and Repeated Vehicle Entry with duplicate alert suppression and lifecycle management (`active` -> `acknowledged` -> `resolved`).
- **Indexed Frame Search & Agentic AI Assistant**: Multi-criteria frame search and a read-only tool-grounded AI assistant that cites supporting `frame_id`s and timestamps without fabricating records.
- **React + TypeScript SaaS Dashboard**: 9-page operational console built with Vite, Tailwind CSS, TanStack Query, and Recharts.

## Quick Start (Local Development)

### 1. Backend (Python 3.12 + SQLite fallback)
```powershell
cd backend
.venv\Scripts\alembic.exe upgrade head
.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```
API docs available at `http://localhost:8000/docs`.

### 2. Frontend (React + Vite)
```powershell
cd frontend
npm run dev
```
Dashboard available at `http://localhost:5173`.

### 3. Run Automated Tests
```powershell
cd backend
.venv\Scripts\pytest.exe -v
```

### 4. Docker Compose (PostgreSQL + Backend + Frontend)
```bash
docker compose up --build
```
- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000/docs`

## Documentation
See `docs/FINAL_REPORT.md` and the `docs/` directory for full architecture, data model, API reference, testing report, and experiments.
