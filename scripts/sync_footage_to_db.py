"""Seed default rules/drone and ingest all real CCTV videos into the configured database."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.core.database import SessionLocal
from app.processing.pipeline import FrameProcessingPipeline
from app.processing.video_extractor import OpenCVVideoExtractor
from app.repositories.seed import seed_initial_data
from app.services.analytics_service import AnalyticsService

DEFAULT_ZONES = [
    ("gemini_generated_video_4ff202e2.mp4", "Main Gate"),
    ("gemini_generated_video_79002c85.mp4", "Warehouse"),
    ("gemini_generated_video_9a477094.mp4", "Parking Area"),
]


async def main() -> None:
    with SessionLocal() as db:
        seed_initial_data(db)
        extractor = OpenCVVideoExtractor()
        pipeline = FrameProcessingPipeline()

        available = {v.filename for v in extractor.list_videos()}
        for filename, zone in DEFAULT_ZONES:
            if filename not in available:
                continue
            steps = extractor.extract_and_analyze(filename=filename, zone=zone, max_frames=5)
            for step in steps:
                await pipeline.process_frame(db, step.frame, step.telemetry)
            print(f"Processed {len(steps)} frames from {filename} ({zone})")

        overview = AnalyticsService().get_overview(db)
        print("Database Overview:", overview.model_dump())


if __name__ == "__main__":
    asyncio.run(main())
