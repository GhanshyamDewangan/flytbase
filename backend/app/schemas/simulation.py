from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class TelemetryInput(BaseModel):
    frame_id: str = Field(..., min_length=1, max_length=64)
    timestamp: datetime
    drone_id: str = Field(..., min_length=1, max_length=64)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    altitude: float = Field(..., ge=0.0, le=5000.0)
    heading: float = Field(..., ge=0.0, le=360.0)
    speed: float = Field(..., ge=0.0, le=200.0)
    drone_status: str = Field(..., min_length=1, max_length=32)
    monitored_zone: str = Field(..., min_length=1, max_length=64)


class FrameInput(BaseModel):
    frame_id: str = Field(..., min_length=1, max_length=64)
    drone_id: str = Field(..., min_length=1, max_length=64)
    timestamp: datetime
    description: str = Field(..., min_length=1, max_length=2000)
    source_type: Literal["simulated_text", "vision_model"] = "simulated_text"
    entity_hints: dict[str, str] = Field(default_factory=dict)
    extra_metadata: dict[str, Any] = Field(default_factory=dict)


class SimulationStartRequest(BaseModel):
    scenario_id: str = Field(default="full_day_patrol", min_length=1, max_length=64)
    speed_multiplier: float = Field(default=1.0, ge=0.25, le=20.0)
    drone_id: str = Field(default="DRONE-FLYT-01", min_length=1, max_length=64)


class SimulationControlResponse(BaseModel):
    session_id: str | None = None
    scenario_id: str | None = None
    scenario_name: str | None = None
    status: str
    speed_multiplier: float = 1.0
    current_frame_index: int = 0
    total_frames: int = 0
    current_frame_id: str | None = None
    current_frame_description: str | None = None
    current_zone: str | None = None
    current_altitude: float | None = None
    current_timestamp: datetime | None = None
    last_error: str | None = None


class SimulationSessionOut(BaseModel):
    id: str
    drone_id: str
    scenario_id: str
    scenario_name: str
    status: str
    speed_multiplier: float
    current_frame_index: int
    total_frames: int
    started_at: datetime | None = None
    ended_at: datetime | None = None
    created_at: datetime


class ScenarioSummary(BaseModel):
    scenario_id: str
    name: str
    description: str
    frame_count: int
    highlights: list[str]
