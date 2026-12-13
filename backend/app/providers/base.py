from abc import ABC, abstractmethod

from app.schemas.perception import PerceptionResult
from app.schemas.simulation import FrameInput


class PerceptionProvider(ABC):
    """Abstract interface for frame perception (simulated text, LLM, or future CV/VLM)."""

    provider_name: str = "base"
    model_name: str = "unknown"
    prompt_version: str = "v1.0"

    @abstractmethod
    async def analyze_frame(self, frame: FrameInput) -> PerceptionResult:
        """Analyze a frame input and return validated structured observations."""
        raise NotImplementedError
