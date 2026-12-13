from app.providers.base import PerceptionProvider
from app.schemas.perception import PerceptionResult
from app.schemas.simulation import FrameInput


class FutureVisionPerceptionProvider(PerceptionProvider):
    """
    Extension interface for future real-video computer vision integration
    (OpenCV frame sampling, YOLO object detection, and Vision Language Models).
    """

    provider_name = "FutureVisionPerceptionProvider"
    model_name = "yolov8-vlm-interface"
    prompt_version = "v1.0"

    async def analyze_frame(self, frame: FrameInput) -> PerceptionResult:
        raise NotImplementedError(
            "FutureVisionPerceptionProvider is an extension interface for OpenCV/YOLO/VLM pipelines. "
            "Use SimulatedTextPerceptionProvider or LLMPerceptionProvider for textual simulation."
        )
