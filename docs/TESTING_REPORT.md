# Testing Report — Drone Security Analyst

## 1. Execution Summary
- **Test Runner**: `pytest 8.4.2` on Python `3.12.10` (`backend/.venv/Scripts/pytest.exe -v`)
- **Total Tests**: 13
- **Passed**: 13
- **Failed / Skipped**: 0
- **Duration**: 2.87s
- **Frontend Build Verification**: `tsc -b && vite build` passed with 0 TypeScript or bundling errors (`dist/assets/index-DDEAtjwm.js`, 675.08 kB).

## 2. Unit Tests (`backend/tests/test_unit.py`)
- `test_frame_and_telemetry_validation`: Verified Pydantic v2 validation accepts valid frames and rejects out-of-range GPS latitude (`120.0`).
- `test_perception_does_not_invent_brand_or_model`: Verified `SimulatedTextPerceptionProvider` extracts `color="white"`, `category="car"`, and leaves `brand=None`, `model=None` in `unknown_attributes`.
- `test_llm_provider_falls_back_when_key_missing`: Verified `LLMPerceptionProvider` falls back to deterministic extraction (`used_fallback=True`) when API credentials are absent.
- `test_nighttime_window_helper`: Verified wrap-around nighttime hour evaluation (`22:00`–`06:00` UTC).
- `test_prompt_injection_guard`: Verified `sanitize_user_query` flags prompt-injection strings while allowing normal security queries.

## 3. End-to-End Scenario Tests (`backend/tests/test_e2e_scenarios.py`)
All 10 mandatory E2E scenarios passed against isolated SQLite test databases with full FastAPI + SQLAlchemy + Rule Engine + Assistant execution:
1. **Scenario 1 (Blue truck enters Main Gate)**: Frame indexed, `veh:blue-ford-f150` extracted.
2. **Scenario 2 (Consecutive frames correlation)**: `S1-F001` (`Main Gate`) and `S1-F002` (`Garage`) grouped into 1 logical event (`observation_count=2`, `zones_visited=["Main Gate", "Garage"]`).
3. **Scenario 3 (Midnight loitering >5 min)**: 6-minute `Main Gate` dwell triggered `RULE_NIGHTTIME_LOITERING` (`high` severity), then transitioned `active` -> `acknowledged` -> `resolved`.
4. **Scenario 4 (Restricted Warehouse entry)**: Person near `Warehouse` triggered `RULE_RESTRICTED_AREA_ENTRY` (`high` severity).
5. **Scenario 5 (Search truck events)**: `GET /api/v1/frames/search?category=truck` returned exact matching frame `S5-F001`.
6. **Scenario 6 (Assistant vehicle count)**: `POST /api/v1/assistant/chat` invoked `get_vehicle_activity` and returned database-backed count (`2`) with supporting frame citations.
7. **Scenario 7 (LLM unavailable)**: Deterministic pipeline extracted `Mercedes Sprinter` without external LLM calls.
8. **Scenario 8 (Duplicate frame ingestion)**: Second submission of `S8-F001` returned `duplicate=True` with `total_frames=1`.
9. **Scenario 9 (Missing telemetry)**: Frame `S9-F001` persisted with `context_status="incomplete_context"` and `telemetry=None`.
10. **Scenario 10 (No matching search results)**: Empty search returned `total=0`, and assistant returned `"No matching records found for your query."` without fabricating records.
