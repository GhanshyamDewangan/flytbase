from app.core.config import Settings, get_settings
from app.providers.base import PerceptionProvider
from app.providers.llm_providers import LLMPerceptionProvider
from app.providers.simulated_perception import SimulatedTextPerceptionProvider


def get_perception_provider(settings: Settings | None = None) -> PerceptionProvider:
    cfg = settings or get_settings()
    if cfg.ai_provider == "deterministic":
        return SimulatedTextPerceptionProvider()
    return LLMPerceptionProvider(cfg)
