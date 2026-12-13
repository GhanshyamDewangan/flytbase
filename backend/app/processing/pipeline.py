import time
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.intelligence import AIProcessingLog, Alert, DetectedObject, Event
from app.models.surveillance import Drone, VideoFrame
from app.providers import get_perception_provider
from app.providers.base import PerceptionProvider
from app.rules.engine import SecurityRuleEngine
from app.schemas.simulation import FrameInput, TelemetryInput
from app.services.correlation_service import TelemetryCorrelationService
from app.services.event_correlation_service import TemporalEventCorrelationService

logger = get_logger(__name__)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


@dataclass
class FrameProcessingResult:
    frame: VideoFrame
    events: list[Event]
    alerts: list[Alert]
    duplicate: bool = False


class FrameProcessingPipeline:
    """
    End-to-end idempotent frame processing pipeline:
    Validation -> Perception -> Telemetry Correlation -> Temporal Event Correlation -> Rule Engine.
    """

    def __init__(
        self,
        perception_provider: PerceptionProvider | None = None,
        telemetry_correlator: TelemetryCorrelationService | None = None,
        event_correlator: TemporalEventCorrelationService | None = None,
        rule_engine: SecurityRuleEngine | None = None,
    ) -> None:
        self.perception_provider = perception_provider or get_perception_provider()
        self.telemetry_correlator = telemetry_correlator or TelemetryCorrelationService()
        self.event_correlator = event_correlator or TemporalEventCorrelationService()
        self.rule_engine = rule_engine or SecurityRuleEngine()

    async def process_frame(
        self,
        db: Session,
        frame_input: FrameInput,
        telemetry_input: TelemetryInput | None = None,
        session_id: str | None = None,
    ) -> FrameProcessingResult:
        # 1. Idempotency guard
        existing = db.get(VideoFrame, frame_input.frame_id)
        if existing is not None:
            logger.info("Duplicate frame_id '%s' skipped idempotently.", frame_input.frame_id)
            return FrameProcessingResult(frame=existing, events=[], alerts=[], duplicate=True)

        # Ensure drone record exists
        if db.get(Drone, frame_input.drone_id) is None:
            db.add(
                Drone(
                    id=frame_input.drone_id,
                    name=f"Drone {frame_input.drone_id}",
                    model="FlytDock-X1",
                    dock_location="Main Dock",
                    status="active",
                )
            )
            db.flush()

        # 2. AI Perception
        t0 = time.perf_counter()
        perception = await self.perception_provider.analyze_frame(frame_input)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        # 3. Telemetry Correlation
        correlation = self.telemetry_correlator.correlate(
            db=db,
            frame=frame_input,
            perception=perception,
            telemetry_input=telemetry_input,
        )

        # 4. Persist VideoFrame + DetectedObjects + AIProcessingLog
        indexed_summary = (
            f"[{correlation.monitored_zone}] {frame_input.description} | "
            f"Objects: {', '.join(o.category for o in perception.objects)}"
        )
        video_frame = VideoFrame(
            frame_id=frame_input.frame_id,
            session_id=session_id,
            drone_id=frame_input.drone_id,
            telemetry_id=correlation.telemetry_record.id if correlation.telemetry_record else None,
            captured_at=_ensure_utc(frame_input.timestamp),
            source_type=perception.source_type,
            raw_description=frame_input.description,
            monitored_zone=correlation.monitored_zone,
            processing_status="processed",
            context_status=correlation.context_status,
            perception_confidence=perception.confidence,
            indexed_summary=indexed_summary,
            extra_metadata={
                "correlation_notes": correlation.notes,
                "uncertainty_notes": perception.uncertainty_notes,
                **frame_input.extra_metadata,
            },
        )
        db.add(video_frame)
        db.flush()

        db.add(
            AIProcessingLog(
                frame_id=video_frame.frame_id,
                task_type="frame_perception",
                provider=perception.provider,
                model_name=perception.model_name,
                prompt_version=perception.prompt_version,
                status="fallback" if perception.used_fallback else "success",
                used_fallback=perception.used_fallback,
                latency_ms=latency_ms,
            )
        )

        detected_rows: list[DetectedObject] = []
        for obj in perception.objects:
            row = DetectedObject(
                frame_id=video_frame.frame_id,
                object_type=obj.object_type,
                category=obj.category,
                color=obj.color,
                brand=obj.brand,
                model=obj.model,
                confidence=obj.confidence,
                attributes={
                    "confirmed_attributes": obj.confirmed_attributes,
                    "unknown_attributes": obj.unknown_attributes,
                    **obj.attributes,
                },
            )
            db.add(row)
            detected_rows.append(row)
        db.flush()

        # 5. Temporal Event Correlation
        events = self.event_correlator.correlate_frame_observations(
            db=db,
            frame=frame_input,
            perception=perception,
            detected_objects=detected_rows,
            monitored_zone=correlation.monitored_zone,
        )

        # 6. Security Rule Engine
        alerts = self.rule_engine.evaluate(
            db=db,
            events=events,
            current_frame_id=video_frame.frame_id,
            observed_at=video_frame.captured_at,
        )

        db.commit()
        db.refresh(video_frame)
        return FrameProcessingResult(frame=video_frame, events=events, alerts=alerts, duplicate=False)
