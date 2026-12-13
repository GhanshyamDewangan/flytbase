import asyncio
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.processing.pipeline import FrameProcessingPipeline
from app.processing.video_extractor import OpenCVVideoExtractor

router = APIRouter(prefix="/footage", tags=["CCTV Footage"])

_extractor = OpenCVVideoExtractor()
_pipeline = FrameProcessingPipeline()


class VideoFileOut(BaseModel):
    filename: str
    size_bytes: int
    fps: float
    total_frames: int
    duration_seconds: float
    width: int
    height: int
    public_url: str | None = None


class ProcessVideoRequest(BaseModel):
    filename: str = Field(..., min_length=1, max_length=255)
    zone: str = Field(default="Main Gate", min_length=1, max_length=64)
    drone_id: str = Field(default="DRONE-FLYT-01", min_length=1, max_length=64)
    sample_interval_seconds: float = Field(default=2.0, ge=0.5, le=30.0)
    max_frames: int = Field(default=6, ge=1, le=30)
    start_time: datetime | None = None


class ProcessVideoResponse(BaseModel):
    filename: str
    zone: str
    frames_extracted: int
    frames_processed: int
    duplicates_skipped: int
    events_touched: int
    alerts_triggered: int
    frame_ids: list[str]


@router.get("/videos", response_model=list[VideoFileOut])
def list_footage_videos() -> list[VideoFileOut]:
    settings = get_settings()
    sb_url = settings.supabase_url.rstrip("/")
    bucket = settings.supabase_storage_bucket
    return [
        VideoFileOut(
            filename=v.filename,
            size_bytes=v.size_bytes,
            fps=v.fps,
            total_frames=v.total_frames,
            duration_seconds=v.duration_seconds,
            width=v.width,
            height=v.height,
            public_url=(
                f"{sb_url}/storage/v1/object/public/{bucket}/{v.filename}" if sb_url else None
            ),
        )
        for v in _extractor.list_videos()
    ]


@router.get("/stream/{filename}")
def stream_footage_video(filename: str) -> FileResponse:
    root = _extractor._footage_root()
    video_path = (root / filename).resolve()
    if not video_path.exists() or video_path.parent != root:
        raise NotFoundError("Video", filename)
    return FileResponse(video_path, media_type="video/mp4")


@router.get("/tracks/{filename}")
def get_footage_tracks(filename: str) -> dict:
    return _extractor.get_video_tracks(filename)


@router.get("/annotated-stream/{filename}")
async def stream_annotated_footage(
    request: Request, filename: str, zone: str = "Main Gate"
) -> StreamingResponse:
    async def _gen():
        for chunk in _extractor.stream_annotated_mjpeg(filename=filename, zone=zone):
            if await request.is_disconnected():
                break
            yield chunk
            await asyncio.sleep(0)

    return StreamingResponse(
        _gen(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@router.post("/process", response_model=ProcessVideoResponse)
async def process_footage_video(
    payload: ProcessVideoRequest, db: Session = Depends(get_db)
) -> ProcessVideoResponse:
    steps = await asyncio.to_thread(
        _extractor.extract_and_analyze,
        filename=payload.filename,
        zone=payload.zone,
        drone_id=payload.drone_id,
        sample_interval_seconds=payload.sample_interval_seconds,
        max_frames=payload.max_frames,
        start_time=payload.start_time,
    )

    processed = 0
    duplicates = 0
    events_count = 0
    alerts_count = 0
    frame_ids: list[str] = []

    for step in steps:
        res = await _pipeline.process_frame(db, step.frame, step.telemetry)
        frame_ids.append(res.frame.frame_id)
        if res.duplicate:
            duplicates += 1
        else:
            processed += 1
            events_count += len(res.events)
            alerts_count += len(res.alerts)

    return ProcessVideoResponse(
        filename=payload.filename,
        zone=payload.zone,
        frames_extracted=len(steps),
        frames_processed=processed,
        duplicates_skipped=duplicates,
        events_touched=events_count,
        alerts_triggered=alerts_count,
        frame_ids=frame_ids,
    )
