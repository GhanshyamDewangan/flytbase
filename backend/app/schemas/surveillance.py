from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class TelemetryOut(BaseModel):
    id: int
    frame_id: str
    drone_id: str
    timestamp: datetime
    latitude: float
    longitude: float
    altitude: float
    heading: float
    speed: float
    drone_status: str
    monitored_zone: str


class DetectedObjectOut(BaseModel):
    id: int
    object_type: str
    category: str
    color: str | None = None
    brand: str | None = None
    model: str | None = None
    confidence: float
    attributes: dict[str, Any] | None = None


class FrameSummaryOut(BaseModel):
    frame_id: str
    session_id: str | None = None
    drone_id: str
    captured_at: datetime
    source_type: str
    raw_description: str
    monitored_zone: str
    processing_status: str
    context_status: str
    perception_confidence: float
    indexed_summary: str
    detected_objects: list[DetectedObjectOut] = Field(default_factory=list)


class FrameDetailOut(FrameSummaryOut):
    telemetry: TelemetryOut | None = None
    related_event_ids: list[str] = Field(default_factory=list)
    related_alert_ids: list[str] = Field(default_factory=list)
    extra_metadata: dict[str, Any] | None = None


class EventOut(BaseModel):
    event_id: str
    event_type: str
    entity_key: str
    title: str
    summary: str
    primary_zone: str
    zones_visited: list[str]
    status: str
    severity_hint: str
    confidence: float
    observation_count: int
    start_time: datetime
    end_time: datetime
    supporting_frame_ids: list[str] = Field(default_factory=list)


class AlertRuleOut(BaseModel):
    rule_id: str
    name: str
    description: str
    rule_type: str
    severity: str
    enabled: bool
    parameters: dict[str, Any]


class AlertRuleUpdate(BaseModel):
    enabled: bool | None = None
    severity: str | None = None
    parameters: dict[str, Any] | None = None


class AlertOut(BaseModel):
    alert_id: str
    rule_id: str
    title: str
    description: str
    severity: str
    status: str
    location: str
    reason: str
    related_event_ids: list[str]
    supporting_frame_ids: list[str]
    triggered_at: datetime
    acknowledged_at: datetime | None = None
    resolved_at: datetime | None = None


class AnalyticsOverviewOut(BaseModel):
    total_frames: int
    total_events: int
    vehicles_detected: int
    persons_detected: int
    active_alerts: int
    high_priority_incidents: int
    incomplete_context_frames: int
    zone_distribution: dict[str, int]
    object_distribution: dict[str, int]


class ActivityBucketOut(BaseModel):
    label: str
    frames: int
    events: int
    alerts: int


class VehicleActivityOut(BaseModel):
    entity_key: str
    category: str
    color: str | None = None
    brand: str | None = None
    model: str | None = None
    observation_count: int
    zones_visited: list[str]
    first_seen: datetime
    last_seen: datetime


class AlertAnalyticsOut(BaseModel):
    total_alerts: int
    by_severity: dict[str, int]
    by_status: dict[str, int]
    by_rule: dict[str, int]


class AssistantChatRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000)
    session_id: str = Field(default="default", min_length=1, max_length=64)


class AssistantChatResponse(BaseModel):
    answer: str
    tools_used: list[str]
    supporting_frame_ids: list[str]
    supporting_event_ids: list[str]
    evidence_count: int
    used_llm: bool


class AssistantMessageOut(BaseModel):
    id: int
    session_id: str
    role: str
    content: str
    tools_used: list[str]
    supporting_frame_ids: list[str]
    supporting_event_ids: list[str]
    created_at: datetime


class DailySummaryOut(BaseModel):
    date: str
    sufficient_data: bool
    data_limitation_note: str | None = None
    total_frames: int
    vehicles_observed: int
    persons_observed: int
    significant_activities: list[str]
    security_alerts_count: int
    repeated_vehicle_observations: list[str]
    unusual_events: list[str]
    narrative_summary: str
    supporting_event_ids: list[str]
