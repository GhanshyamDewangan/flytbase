# AI Usage & Engineering Methodology

## How AI Was Used in This Project
1. **Runtime AI Architecture (Product Feature)**:
   - Provider-independent `PerceptionProvider` supporting OpenAI, Anthropic, and Groq with `httpx`, exponential-backoff retries, timeouts, Pydantic v2 validation, and prompt versioning (`v1.0`).
   - Deterministic `SimulatedTextPerceptionProvider` fallback ensuring zero-dependency operation without external API keys.
   - Tool-based `SecurityAssistantAgent` restricted to 8 read-only backend tools, preventing raw SQL execution and enforcing citation of `frame_id`s and timestamps.
   - Prompt-injection guard (`sanitize_user_query`) blocking instruction-override attempts.

2. **Development Workflow**:
   - AI coding assistance was used for structured scaffolding, boilerplate generation, and test authoring, with every module, migration, API endpoint, frontend build, and experiment verified through actual execution (`alembic upgrade head`, `pytest`, `tsc -b && vite build`, `scripts/run_experiments.py`).
