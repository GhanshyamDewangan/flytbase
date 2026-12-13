from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class PerceivedObject(BaseModel):
    object_type: Literal["vehicle", "person", "animal", "equipment", "unknown"]
    category: str = Field(..., min_length=1, max_length=64)
    color: str | None = None
    brand: str | None = None
    model: str | None = None
    entity_hint: str | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)
    confirmed_attributes: list[str] = Field(default_factory=list)
    unknown_attributes: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0, default=0.85)


class PerceivedActivity(BaseModel):
    activity_type: str = Field(..., min_length=1, max_length=64)
    description: str = Field(..., min_length=1)
    confidence: float = Field(ge=0.0, le=1.0, default=0.85)


class PerceptionResult(BaseModel):
    frame_id: str
    source_type: Literal["simulated_text", "llm_text", "vision_model"] = "simulated_text"
    objects: list[PerceivedObject] = Field(default_factory=list)
    activities: list[PerceivedActivity] = Field(default_factory=list)
    location_context: str | None = None
    confidence: float = Field(ge=0.0, le=1.0, default=0.85)
    uncertainty_notes: list[str] = Field(default_factory=list)
    provider: str = "SimulatedTextPerceptionProvider"
    model_name: str = "deterministic-nlp-v1"
    prompt_version: str = "v1.0"
    used_fallback: bool = False
